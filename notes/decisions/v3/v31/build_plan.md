# v3.1 build plan (15 Dec 2026, v3.1 thread)

Builds the `ADVICE.md` v3.1 step (lines 67-69, 98-101, 254-259): the entity-centric actor-critic and hand size above
8. Trains with A2's recipe (owner, 15 Dec: gamma 0.99, GAE lambda 0.95, v3 reward unchanged). Times are SGT.

**Out of scope:** two-step factored Tarot targeting (ADVICE 69 makes it conditional; ADVICE 263 places it after v3.1
"if Arcana packs are underused"; owner asked 15 Dec, recommendation: leave out). No change to the reward, the action
table, the visit cap, AO1, or the deal streams.

**Ablation B twin:** A2 (`ABLATION_A2` in `tests/test_v3_trainer.py`). v3.1's recipe is `ABLATION_A2` plus
`--policy v31 --hand-cap 16` and run name `v3_1_sK`; nothing else differs.

## 1. Facts (checked 15 Dec)

| Fact | Where |
|---|---|
| A2's actor trunk flattens every obs key but the shop-row keys, so it reads the five `menu*` keys (5 x 2,304 = 11,520 floats). The critic drops them. | `scripts/v3_policy.py:101-137` |
| Hand play: the table is PlayHand combos (sizes 1-5, `itertools.combinations` order), then Discards, then the rest. Above 8 cards each kind is a random 218-subsample (`CARD_COMBO_BUDGET`), so no fixed slot-to-cards map exists; the slot head turns off. Plays and discards are never moved by the whole-table subsample and always sit in the first 436 indices. | `native/.../table.rs:32,110-117,135-244`; `scripts/slot_head.py` |
| Hand rows: `hand_card` is fixed at 8 rows (native `env.rs:24`, `MAX_COUNTS_V3[0]`, Python `v3_shapes.MAX_COUNTS_V3`). | |
| A2 V3_DEV games: 719 of 131,577 hand decisions had a hand-size setting or hand length above 8 (155 of 3,000 games). Arcana packs opened 0.18 per game; Tarot actions per game: BuyAndUse 1.0, UseConsumable 0.08 (254 actions; Astra counts 78 in-hand uses in the hand-event stream, 0.026), PickPackCard about 0.24 (Astra: 734 events). | `jobs/v3a2/run/eval/v3_0_short_30M_dev/ckpt/*.jsonl` |
| Entity columns: joker, consumable and shop_item column 0 is the center key id / `NUM_CENTER_KEYS`; playing-card rows (hand, pack) have no center key. | jackdaw `env/observation.py:10-25` |

## 2. Observation contract: `hand_cap=32` (obs v3 only)

**Amendment 3 (15 Dec, owner):** 32 hand rows, sentinel 33 (owner: Showman with several Turtle Beans has no real
limit; "there is a very slim chance we ever get to that part"). Built in f233da37; read 32 for 16 and 33 for 17 in
amendment 1 and below.

**Amendment 1 (15 Dec, council step 1, Astra's blocker, checked in jackdaw `generated.rs` j_turtle_bean `h_size` 5
and `cards.rs` `change_size`):** a fresh Turtle Bean takes Red Deck to 13 cards in ordinary play (16 blind entries in
A2's V3_DEV games), so 12 rows would drop selected cards. The cap is 16 (`v3[V3_HAND]` already normalises by 16), and a
selected card above it is written as 17, never dropped. The text below reads 16 where it said 12.

A new env option `hand_cap` (int, 8 or 16, default 8), accepted only under `obs_version="v3"`. `hand_cap=8` is v3
byte for byte (every v3.0, A and A2 model and golden stays as it is). `hand_cap=16` changes exactly two things:

| Key | Shape | Content |
|---|---|---|
| `hand_card` | (16, 15) | rows 9-16 filled for hand cards 9-16, by hand position, same encoding (v2/v3 public processing, face-down rule) as rows 1-8; zero rows past the hand length. `entity_counts` high for hand becomes 16; the count is min(hand length, 16). |
| `hand_refs` (new) | (436, 6) float32 | row i describes action i: `[kind, c1, c2, c3, c4, c5]`, kind 1 = PlayHand, 2 = Discard, 0 = anything else; c = one-based hand positions of the selected cards in ascending order, 0 = absent, 17 = selected at a position above 16 (no visible row). All zero outside the hand-play phase. |

Rules:
- A selected card at hand position above 16 is written as 17, so the card count and order stay right; the env counts
  such decisions in `hand/ref_overflow` (reported in training and evaluation; tested by an injected hand above 16). A play/discard entry at index 436 or above is impossible by the table rule; assert it.
- Both routes (native and the Python evaluation route over the official wheel) emit the same bytes.
- Every other key is identical to `hand_cap=8` for the same state.
- The consumable encoder gets the normalised slot position (Astra finding 2): in-hand UseConsumable indices are
  scored by index, so slot order must reach the network.

## 3. Policy contract: `V31Policy` (`scripts/v31_policy.py`)

**Amendment 2 (15 Dec, council step 1, Neon B2-B4 and F1-F2):** LayerNorm(64) on every entity encoder's output rows;
`pack_card` shares the `hand_card` encoder (same schema); the hand head projects per-card encoder outputs before the
gather and has one hidden layer (`-> 64 -> Tanh -> 1`); `hand/ref_overflow` joins `GATE_TOTAL_KEYS`; `v3_eval.py`
records the maximum hand length and decisions above 8 and above 16 per game; P1 grows (finite gradients with empty
sets, exact masked max, menu bias at init, actor/critic isolation, cards 9-16 matter); new check E1.

Separate actor and critic encoders (`share_features_extractor=False`, as v3.0: no gradient sharing). Each side:

- **Entity encoder.** One center-key embedding per side (`NUM_CENTER_KEYS + 1`, 32, padding 0), shared by every keyed
  set. Per set (hand_card, joker, consumable, shop_item, pack_card): rows `[features without the key column,
  key_emb(key)]` (no key for playing cards) -> Linear -> SiLU -> Linear -> SiLU, width 64, rows past
  `entity_counts` masked. Pool each set by masked sum, masked max and one learned-query attention (each zero for an
  empty set).
- **Trunk.** `[global, v3, hand_summary, entity_counts, the pooled sets]` -> LayerNorm -> [256, 256] SiLU. No
  `menu*`, shop-row or `hand_refs` key enters a trunk.
- **Critic extra:** the pooled shop rows of the decision (sum and max of `SiLU(Linear([row without KEY,
  key_emb(KEY)], 64))` over the populated `shop_refs`, as `V3CriticExtractor.pool_rows`).

Actor logits over the 2,304 actions:
- every action: `action_net(latent)` plus the menu bias `menu channels (5) @ menu_weights` (init 0.5, 0.5, 0, 0, 0
  as ScoredMenuPolicy).
- **Hand head** (hand-play phase, rows with `hand_refs` kind > 0): logit = menu bias + head, replacing the index
  term (the slot is scored from what it does). Head input per slot: `slot_head.slot_features` generalised to N cards
  (sum and max of the selected raw card rows, rank/suit counts of selected and kept cards, card count; gather the at
  most five selected cards, never an (S, N, 15) broadcast), the sum of the selected cards' encoder outputs (from the
  actor's hand_card encoder), kind one-hot (2), the slot's 5 menu channels, plus a projection of the latent; 64 -> 64
  -> 1 with Tanh, last layer zero at init.
- **Shop head** (shop and pack_opening phases): populated `shop_refs` rows scored as `V3Policy` does (row without
  KEY + key_emb, plus a context projection of the latent), every other index NEG.
- Works for `hand_card` of any row count and requires `hand_refs`; refuses a space without it.

Cost rule: every head runs on populated rows only (gather / index_put), as v3.0.

## 4. Trainer and evaluation

- `train_ppo_baseline.py`: `--policy v31` (V31Policy, needs `--obs-version v3`) and `--hand-cap {8,16}` (default 8;
  v31 needs 16). Both in the manifest, the resume checks and `check_effective_v3`. Recipe test `V31` in
  `tests/test_v3_trainer.py` = `ABLATION_A2` + `--policy v31 --hand-cap 16`, run name `v3_1_s1`; the test asserts the
  only differences from `ABLATION_A2` are policy, hand_cap and run_name.
- `v3_eval.py` reads `hand_cap` from the copy's manifest flags and builds the env with it; identity records it.

## 5. Checks (launch blockers)

| # | Check |
|---|---|
| H1 | For hands of at most 8 cards, `hand_refs` equals `slot_head.layout_tables` (kind and cards) on live states, both routes. For injected 9-16-card hands, every row equals its action table entry (kind, exact card positions), also under a second table RNG seed. |
| H2 | Route parity with `hand_cap=16`: lockstep natural games, every key equal (extends the v3 lockstep test), including states with 9-16 cards and one above 16 (the 17 sentinel and the counter) (Juggler / Turtle Bean / Paint Brush / The Serpent, by injected snapshot). |
| H3 | `hand_cap=8` unchanged: the v1/v2/v3 golden checks pass as before; for the same state, `hand_cap=16` keys other than `hand_card`, `hand_refs` and `entity_counts`' space equal `hand_cap=8`'s. |
| H4 | Determinization (N1) extended to `hand_cap=16`, with a face-down and a Stone card beyond position 8, table RNG held fixed. |
| H5 | Every legal play/discard index has a `hand_refs` row, over many deals; `hand/ref_overflow` reported. |
| P1 | V31Policy: changing padded entity rows (past `entity_counts`) leaves logits and value bit-identical; a menu key never reaches a trunk; one update changes actor encoder, hand head, shop head and critic; save -> load reproduces actions. On one mixed batch (Astra finding 3): a fresh hand head gives exactly the menu bias on play/discard rows and ignores action_net there; in-hand consumable indices keep action_net; unpopulated shop/pack indices are NEG; forward, evaluate_actions and get_distribution agree after an update; empty sets give finite values and gradients; a 17 card is counted and read as a zero row. |
| P2 | Hand head equivalence: for a hand of 8 or fewer cards, the generalised slot features equal `slot_head.slot_features` on the same selection. |
| T1 | Recipe and resume tests (N4 pattern) with `--policy v31 --hand-cap 16`. |
| S1 | Mac smoke: 2 vs 3 lanes, 5 minutes each; gates at least 200 steps/s per lane and peak RSS at most 4 GB per lane (ADVICE risk 4). |
| E1 | A tiny v31 checkpoint (2 updates) through `v3_eval.py` on 4 non-panel V3_DEV deals over the official wheel: `hand_cap` in identity flags, 0 masked actions, dead ends and truncations, A7, `ao_check`. |
| N5 | Standing guards and `notes/minimum_tests.md`. |

## 6. Work split

- **Track N (native + both env routes):** section 2, checks H1-H5, in its own worktree and venv.
- **Track P (policy + trainer + evaluation):** sections 3-4, checks P1, P2, T1, against a hand-built
  `hand_cap=16` space until Track N lands.
- **Integration (this thread):** merge, run all checks, one blockers-only review round (Opus 5.5 or Neon), smoke,
  launch.
