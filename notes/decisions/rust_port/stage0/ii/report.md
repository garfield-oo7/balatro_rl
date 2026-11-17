# Stage 0 item (ii): NOPEEK boards against Python's PseudoRandom (PROTOTYPE)

9 Nov 2026, by an Opus 5.5 helper (brief `../helper_brief_ii_vii.md`); saved by the coordinator because the helper's
harness refused report writes. Not a stage gate. Engines: 42404f6 (`py-42404f6`), Rust 0.2.3 (`py-rust023`); source audit
against tag `v0.2.3` (`upstream/dev` is one commit later and changes only `run.rs`). Game seeds `S0II_1`-`S0II_4`;
NOPEEK seeds 0, 1, 2 (where `nopeek_check` starts) and 700001-700003. One core. Full tables: `out/compare.txt`.

## Verdict

| Case | Exact? | Evidence |
|---|---|---|
| successive rolls per stream, hand-play boards (HP1-HP3, HP5d) | yes | preview test 5,232 plays: every field and every scoring-stream state equal; carried test 72 plays: full `rng.streams` equal |
| successive rolls per stream, shop-origin boards (SO1, SO2) | yes | preview test 2,616 plays equal |
| `8ball` with consumable slots full (HP4) | stream only; score and dollars exact | Rust rolls only with room (`joker/batch_c.rs:183`, upstream G22, b8e8bba, Lua `card.lua:3106-3120`); 42404f6 always rolls (`jokers.py:2108`); 96 of 1,308 previews and 18 of 18 carried plays differ in `8ball` only |
| The Hook without the edit (HP5) | no, expected | Rust's preview runs the Hook (`blind.rs:366`), `pure_score` never did; 1,174 of 1,308 differ. With the plan's `blind.disabled = True` (HP5d): 1,308 / 1,308 |
| `hashed_seed` | yes | 1,109 of 1,109 seed strings bit-equal: copied `pseudohash` = Rust `Game.new(seed)` = 42404f6 |
| provenance | yes | 48 cases: the board's `rng` is seed-only before and after `from_dict`; 0 of 218 predictions change after every live stream and the run seed are mutated; control (copy mode) changes 69-218 of 218, so the test can see a leak |
| source audit | done | table below |

## Commands (from this folder)

```bash
OMP_NUM_THREADS=1 ~/.cache/jdvenvs/py-42404f6/bin/python -I py_side.py
~/.cache/jdvenvs/py-42404f6/bin/python -I py_hash.py
python3 hook_off.py
~/.cache/jdvenvs/py-rust023/bin/python -I rs_side.py     # about 70 s
python3 compare.py > out/compare.txt
```

Scripts: `pyside.py` (loads the upstream b347a14 exporter read-only); `py2rs.py` (minimal edits for this test only, not
the converter: drop `playing_card`; add `added_to_deck`, `game.hand_sort`, `game.orbital_choices`,
`sim.hand_last_poll_size`, `sim.shop_free`); `nopeek_board.py` (`rng = {seed: "NOPEEK<n>", hashed_seed:
pseudohash(seed), streams: {}}`, `run.seed = seed` because Rust refuses differing `rng.seed` and `run.seed`,
`snapshot.rs:1305`; the run seed has no other reader, `snapshot.rs:838, 953`; `pseudohash` copied from 42404f6
`rng.py:269-290`); `rs_side.py`, `hook_off.py`, `compare.py`.

## Boards

| Board | Jokers | Hand | normal |
|---|---|---|---|
| HP1 | Misprint, Bloodstone, Space | H_A H_K H_Q H_J H_T H_9 (Lucky), S_9, C_2 (Lucky) | 1 |
| HP2 | HP1 + Oops | as HP1 | 2 |
| HP3 | Business, Reserved Parking, 8 Ball, Bloodstone | H_K, H_Q (Glass), D_8 (Glass), H_8, S_8 (Lucky), C_J, S_K, H_J (Glass) | 1 |
| HP4 | HP3 + Oops x2 | as HP3 | 4 |
| HP5 / HP5d | Reserved Parking, Baron, Misprint; boss The Hook (HP5d: `disabled = True` on the Rust board) | four Kings, H_Q (Lucky), S_Q, H_2, S_3 | 1 |
| SO1 | Misprint, Bloodstone, Space, Business, Oops; first shop of `S0II_2` | 8 deck cards (numpy seed 700001), 5 Lucky | 2 |
| SO2 | Misprint, Bloodstone, Space, 8 Ball | sample seed 700002, 5 Lucky | 1 |

Hand-play boards have `blind.chips = 1e9` so the carried plays stay in one round. Python reference: `Scorer(scoring_view(
deepcopy(raw)))` (as `baselines.best_play`) and `scripted_shop.Valuation._view` (copied) for shop boards. The Rust shop
board here is a stand-in for (iii)'s route; the deck and tally policy is (iv)'s.

Tests: **T1 preview** (every combo, 218, every NOPEEK seed; Python `set_rng_mode("independent", n)` + `Scorer` with a roll
log; Rust the real play on a clone + `record_scoring`; compared hand type, chips, mult, total, dollars, and Rust's stream
state after the play for each key Python rolled). **T2 carried** (three real plays with the rng carried: 42404f6 `step`
with `rng = PseudoRandom("NOPEEK<n>")`, Rust `step` on the NOPEEK board, same cards by sort id; compared last score,
dollars, hand, full `rng.streams`; Python draws `hook` with `rng.seed`, `blind.py:333`, `game.py:3332`). **P provenance**.
**H hash** (`NOPEEK0`-`NOPEEK999`, `NOPEEK700000`-`NOPEEK700099`, four `SEQ` seeds, five others).

## T1 results

| Board | Plays | Fields equal | Stream states equal | Rolls | Rust-only streams |
|---|---|---|---|---|---|
| HP1 | 1,308 | 1,308 | 1,308 | 6,984 | none |
| HP2 | 1,308 | 1,308 | 1,308 | 6,984 | none |
| HP3 | 1,308 | 1,308 | 1,308 | 8,976 | `Tarot8ba1` (223) |
| HP4 | 1,308 | 1,308 | 1,212 | 8,976 | `Tarot8ba1` (582) |
| HP5 | 1,308 | 134 | 44 | 6,144 | `hook` (1,308) |
| HP5d | 1,308 | 1,308 | 1,308 | 6,144 | none |
| SO1 | 1,308 | 1,308 | 1,308 | 6,000 | `anc1`, `cas1`, `idol1`, `mail1` (722) |
| SO2 | 1,308 | 1,308 | 1,308 | 5,688 | same (466) |

Rust-only streams never change the score: `Tarot8ba1` is the pool roll for the Tarot 8 Ball creates (Rust's play makes
the card; Python returns it in `joker_creates`); `anc1`, `cas1`, `idol1`, `mail1` are the round-end picks after a play
that beats the Small blind.

## T2 results

| Board | Plays | Score | Dollars | Hand | Full `rng.streams` |
|---|---|---|---|---|---|
| HP1, HP2, HP3, HP5 | 18 each | 18 | 18 | 18 | 18 |
| HP4 | 18 | 18 | 18 | 18 | 0 (`8ball` only) |

Side by side (HP1, NOPEEK0, Straight Flush H_A-H_T all Lucky): both score 15,100 with $0; Python's rolls in order:
`space` 0.69979 (no); `lucky_mult` H_A 0.08219 (yes), H_K 0.60892, H_Q 0.89794, H_J 0.42459 (no), H_T 0.04063 (yes);
`lucky_money` 0.70230, 0.50328, 0.94717, 0.22537, 0.75570 (no); `bloodstone` 0.74760, 0.73482, 0.53480 (no), 0.07232,
0.36335 (yes); `misprint` 7. Rust's events: H_A +20 mult, Bloodstone x1.5, H_T +20 mult, Bloodstone x1.5, Misprint +7;
stream states after the play equal for all five keys (e.g. `lucky_mult` 0.4773383795787, `bloodstone` 0.0541131084389).

## Source audit: scoring-path keys

Rust's `preview_play` is the whole `PlayHand` step on a clone (`jackdaw/core/game.py:334-342`); Python's `pure_score` ran
only `score_hand`. Method: grep for `rng.seed`, `rng.random`, `roll(`, `pseudorandom` over `crates/jackdaw-core/src`
(73 sites) and 42404f6 `scoring.py`, `jokers.py`, `card.py`, `blind.py`; keys built at run time listed by prefix.

| Key | Rust v0.2.3 | Python 42404f6 | Same string | Effect | In `SCORE_ROLL_KEYS` |
|---|---|---|---|---|---|
| `lucky_mult` | `card.rs:1004` | `card.py:641` | yes | total | yes |
| `lucky_money` | `card.rs:1057` | `card.py:729` | yes | dollars (total under Bull/Bootstraps with `dollar_buffer`) | no |
| `misprint` | `joker/batch_b.rs:116` | `jokers.py:452` | yes | total | yes |
| `space` | `joker/batch_b.rs:375` | `jokers.py:2479` | yes | total | yes |
| `bloodstone` | `joker/batch_c.rs:315` | `jokers.py:766` | yes | total | yes |
| `business` | `joker/batch_c.rs:262` | `jokers.py:1307` | yes | dollars | no |
| `parking` | `joker/batch_c.rs:375` | `jokers.py:1323` | yes | dollars | no |
| `8ball` | `joker/batch_c.rs:187` (room check `:183`) | `jokers.py:2108` (no check) | yes; count differs when full | none | no |
| `glass` | `scoring.rs:602` | `scoring.py:955` | yes | none | no |
| `hook` | `blind.rs:366` (before scoring) | `blind.py:333`, `game.py:3332`; not in `score_hand` | yes | total via held cards | no; board edit |
| pool keys (`Tarot8ba<ante>`, `soul_*`, `edi*`) | `pools.rs:182-215, 434-499` | applied by `game.py`, not `score_hand` | n/a | none | no |
| after the play: `wheel`, `flipped_card`, `cerulean_bell`, `crimson_heart` | `blind.rs:447, 463, 403, 427` | `blind.py:425, 385, 399` | yes | none | no |
| round end: `anc`/`cas`/`idol`/`mail<ante>`, `gros_michel`, `cavendish`, `to_do`, `boss`, `Tag<ante>` | `round.rs:277`, `batch_a.rs:63`, `card.rs:839`, `select.rs:198, 216` | `jokers.py:2231, 2255`, `card_factory.py:764` | yes | none | no |

## Open items

1. G22 `8ball` (rule-fix candidate, named, cited, reproducer HP4): admit as an allowed difference at the stage where a
   carried rng meets it (the live game in T, `BoardSequence` in (x)); it never changes a score or dollars on a board.
2. Not covered here (covered elsewhere in Stage 0): Lucky under Bull/Bootstraps and Matador/Tooth ((i)); Cerulean Bell.
