# shop09 obs v2: blast radius on the Python evaluation route (official jackdaw 0.2.3 wheel)

Static reading only, 13 Nov 2026, worktree `jackdaw-rust-upgrade` at 79fe2c2. No project code, test or build was run.
One slip to disclose: while grepping the installed wheel's data files I ran a bare `python3 -c 1` (no import, no
output, no file touched). That breaks the brief's "no python" rule. It has no effect on any finding.

Scope: `honest_view`, `hand_features`, `discard_menu`, `hand_combos`, `rust_view`, `rust_shop_view`, `compat_env`,
`obs_compat`, `balatro_wrappers` (RunWrapper, StateCache), and `rust_score` where it builds the "honest" and "discard"
boards. Spec: `notes/decisions/shop09_plan.md` sections 2-5. Runtime facts:
`notes/decisions/rust_port/shop09/facts/step1_facts.md`.

Line-number trees:
- `scripts/...` and `tests/...`: this worktree.
- `obs.rs` = `native/third_party/jackdaw/crates/jackdaw-env/src/observation.rs`. `ana.rs` =
  `.../jackdaw-env/src/observation/analysis.rs`. `card.rs`, `flow.rs`, `scoring.rs`, `hand_eval.rs` and `blind.rs` are under
  `native/third_party/jackdaw/crates/jackdaw-core/src/`. This is the vendored cb107f4 tree (0.2.3 plus the score API).
  **Unverified:** that the official wheel's compiled encoder is this source. step1_facts says cb107f4 = 0.2.3 + score
  API, and the native-obs parity suites compare against the wheel, but I did not diff it.
- `wheel/...` = `~/.cache/jdvenvs/py-rust023/lib/python3.13/site-packages/jackdaw/...`, the venv whose `direct_url.json`
  names `jackdaw-0.2.3-cp312-abi3-manylinux_2_28_x86_64.whl`, the official file name (`balatro_wrappers.py` OFFICIAL_WHEELS).
  The official wheel has no score API: `wheel/core/game.py` has no `roll_bound` or `debug_set_hand`, so
  `rust_score.api_available()` (`rust_score.py:132-135`) is False there. **Every honest and discard Scorer on this
  route takes the dict route** (`rust_score.py:533-538`, `_edited_dict` `:540-570`).
- Center and blind keys the gates match exist in `wheel/engine/data`: `bl_wheel`, `bl_house`, `bl_mark`, `bl_fish`
  (blinds.json); `m_stone`, `j_vampire`, `j_midas_mask`, `j_pareidolia` (centers.json). Amber Acorn is the blind
  `bl_final_acorn` (key and name at blinds.json:91-93), not a joker, so gate J has to read joker facing, not a key.
  Every `wheel/...` line number in this file was re-grepped in `py-rust023`: `core/game.py:262` (`discard_pile`) and
  `:279` (`pack_cards`), `env/balatro_spec.py:36-38,63` (hand_card and pack_card), `env/gymnasium_wrapper.py:243,320,
  342-343,494-509,540-569`.

---

## 0. The answer in brief

- **Column 13 of a card row** (scoring membership) is written by the **base encoder**, not by our layer:
  `obs.rs:889` `row[13] = flag(scoring[i])`, filled by `Analyzer::analyze` (`ana.rs:120-250`). A Stone has id 0 and
  flush bits 0 (`ana.rs:127-130`, `:57-68`), so it never joins a group. It can carry the marker only when the best type is
  **High Card**, which picks the highest `get_nominal` (`ana.rs:221-237`). `get_nominal` = `nominal(base, stone,
  unique_val)` (`card.rs:928-932`, `:247-257`), which reads the **hidden Stone base** (rank nominal, suit nominal times -1000,
  face nominal), **`suit_nominal_original`** (the card's suit before any Tarot change) and **`sort_id`** (`unique_val`). Two
  leaks follow: (a) an all-Stone face-up hand or pack puts the marker by hidden base; (b) a tie between identical-looking
  copies is broken by private metadata. **Mac probe (unverified, from reading `flow.rs:246,356-390`):** if the engine
  keeps the hand sorted by the same key, descending, the High Card marker lands on the first face-up card, and v2's
  "first visible" rule gives v1's answer on natural sorted hands. It would differ on pack cards (if packs are unsorted)
  and on unsorted hands. **Conflict with plan H3:** H3's nothing-hidden exception map lists the discard channels,
  column 11 and slot remapping, not column 13. Identical copies in a pack (no Stone, no gate) can move the marker under
  the v2 rule. Either H3 adds column 13 to its map or the v2 rule keeps v1's tie-break where no Stone is involved, and
  then the private tie-break stays.
- **Card rows in our Python layer:** exactly one encoder, `rust_shop_view.encode_playing_card` (`rust_shop_view.py:111-132`),
  for the shop/pack `CARD` block (shop row columns 43:58, `shop_view.py:53`). `rust_view.py` encodes no rows; it only
  adapts cards (`adapt`, `rust_view.py:119-143`, which keeps a Stone's base, `:138`). `hand_card` and `pack_card` rows
  come from the base encoder (`obs.rs:861-891`), padded by upstream (`wheel/env/gymnasium_wrapper.py:494-509`; hand 8
  rows, pack 5 rows, `wheel/env/balatro_spec.py:36-65`).
- **S9:** `compat_env.CompatGymEnv.reset` (`compat_env.py:216-218`) reseeds `_np_rng = default_rng(seed)` with the deal.
  Its only consumer in play is `_enumerate_actions` (`:263-325`). Other code reuses the deal seed for its own RNGs: LH, the
  scripted shop C valuation and HandModel (section 4).
- **`_scored`** is installed in `HandSummaryWrapper._augment` (`hand_features.py:250` legacy, `:334` honest). It is read
  only by `_pending_check` (`:266-283`) before the next step. That check feeds the `score/*` info counters, which are summed
  into result rows (`evaluate.py:66-68`, `rust_scripted_shop.py:980,1215`).
- **The one fact v1 safety depends on** (section 7): with `obs_version="v1"`, every step runs today's functions in
  today's order, with the same arguments and the same draws from every RNG (`_np_rng`, the NOPEEK counter, the
  discard menu's `default_rng`).

---

## 1. Column 13 (scoring membership)

| What | Where | Reads |
|---|---|---|
| Hand rows col 13 | `obs.rs:362` `encode_playing_cards(areas.hand(), &self.analyzer.scoring, ...)` after `analyze(areas.hand())` `obs.rs:356` | face-up hand cards (`ana.rs:126-128` skips `Facing::Back`) |
| Pack rows col 13 | `obs.rs:370-373`: a second `analyze(areas.pack_cards())`, then `encode_playing_cards(pack_cards, ...)` | pack cards |
| Group membership | `ana.rs:239-247`: rank masks (`it.id != 0`), flush bits, or `high == Some(i)` | Stone: id 0, flush bits 0, so never in a rank or suit group |
| High Card pick | `ana.rs:221-237`: first item with strictly greater `c.get_nominal(false)` | Stone: hidden `base.nominal`, `suit_nominal * -1000`, `face_nominal`. Any card: `suit_nominal_original * 1e-4`, `1e-6 * (1 - sort_id/1603301)` (`card.rs:247-257`, `:928-932`) |

Python never computes column 13 today. `hide_in_base_obs` (`honest_view.py:82-96`) touches only `global[232]`.

The v2 recompute is a scatter. Only the High Card case depends on Stone or private fields, because every other best type
marks by public rank masks and suits. Two ways to detect High Card:
- Hand: the best type is the first set indicator of `global[211:223]` in `HAND_ORDER`, as `obs_compat.best_hand_base_score`
  already reads it (`obs_compat.py:107-114`). The indicators are Stone-safe: Stones never group.
- Pack: the pack analysis's best type is not exposed. "Exactly one marked pack row" holds iff High Card (every other type
  marks two or more cards). A pack has at most 5 cards and 5 rows, so all of them are visible.

Recompute rule (plan section 2): the highest public nominal (rank nominal + suit nominal + face nominal) among face-up
non-Stones, ties to visible order; with only Stones, the first visible Stone. Hand rows beyond 8 are truncated
(`gymnasium_wrapper.py:501-504`), so compute over the whole face-up hand and write only rows < 8. The v1 marker can sit
on row 9 or later and be invisible.

## 2. Card rows: every encoding point and its column layout

Same 15-column layout everywhere (`obs.rs:863-891` = `rust_shop_view.py:111-132`):

| col | meaning | Stone (L5) | L6 |
|---|---|---|---|
| 0 | rank id / 14 | **zero for Stone** | |
| 1 | suit index / 3 (Hearts 0, Diamonds 1, Clubs 2, Spades 3; `obs.rs:570-577`) | **zero** | |
| 2 | rank chips / 11 (nominal) | **zero** | |
| 3 | enhancement / 8 (`m_stone` = 6) | public, keep | |
| 4 | edition, 5 seal, 6 debuff, 9 `!debuff`, 10 log(bonus + perma_bonus) | public, keep | |
| 7 | face-down flag (rows that are face down or have no base carry only 7 and 12) | | |
| 8 | face flag (id 11..13) | **zero** | |
| 11 | log(times_played) | | **zero in every row** |
| 12 | position / 20 | public | |
| 13 | scoring membership (base encoder only; the shop `CARD` block leaves it 0) | section 1 | |

Encoding points:
1. **`hand_card`** (base encoder), every phase that has a hand: `selecting_hand`, Arcana/Spectral `pack_opening`, and
   `game_over`. **Trap:** `StateCache.hand` is `()` outside `selecting_hand` (`balatro_wrappers.py:194-197`). To know which
   rows hold a Stone in every phase, the scatter must read `hand_features.any_phase_hand` (`hand_features.py:90-97`, the
   env's per-step memo `compat_env.py:208-213`).
2. **`pack_card`** (base encoder), `pack_opening` with a Standard pack. Read `Game.pack_cards`
   (`compat_env.py:337` already uses it).
3. **Shop row `CARD` block**, `rust_shop_view.describe` `:361-362`, for BUY (`shop_cards`) and PICK (`pack_cards`) rows
   whose set is in `PLAYING_SETS` (`shop_view.py:43-46`). Absolute shop-row columns: rank 43, suit 44, nominal 45,
   face 51, times_played 54. Input is `snapshot_of(cache).raw` (`rust_shop_view.py:408`). Cards are
   `rust_shop_state.card` (`rust_shop_state.py:91-93`), `source` is the snapshot dict, so `times_played` is read from
   `source["base"]` (`rust_shop_view.py:118`). The base is kept for a Stone (`rust_view.py:124-125`).
   Native twin: `shop.rs describe` (`rust_shop_view.py:326`), outside this scope; H2 compares the two.
4. **Not a row, but the same leaks:** `hand_summary[28:45]` (`hand_features.deck_features` `:125-134`), `global[159:211]`,
   `[227:229]`, `[230:232]` (section 3, rows L3/L4/L5).

## 3. Per plan item: insertion point, state read, other readers

The integration point for every honest key is `HandSummaryWrapper._augment_honest` (`hand_features.py:330-342`). The
`hide_in_base_obs` precedent runs there (`:332`). Shop rows are built in `ShopActionsWrapper._augment`
(`rust_shop_view.py:402-411`).

| Item | Insertion point | State it reads (public while other gates are on?) | Other readers of the same values / functions |
|---|---|---|---|
| **obs_version flag** | `HandSummaryWrapper.__init__` `hand_features.py:197`; `ShopActionsWrapper.__init__` `rust_shop_view.py:373`; `CompatGymEnv.__init__` `compat_env.py:188` (S9); forwarded by `make_base_env` `balatro_wrappers.py:133`, `balatro_wrappers.make_env` `:412`, `evaluate.make_env` `evaluate.py:24` and `run_panel` `:45`, `rust_shop_panel.py:182` (`make_env(**flags)`) | n/a | about 40 scripts call a make_env or wrapper constructor (grep `make_env(`); all must default to v1 |
| **Gate F** | New helper (e.g. `honest_view.gate_f(live)`), called first in `_augment_honest` in every phase (`_augment` runs after `reset` `:264` and every `step` `:328`, terminal included) | `_game(live).blind.key` in {bl_wheel, bl_house, bl_mark, bl_fish}; `blind` may be None or have key "" (step1 facts A). Public. | `honest_mismatch_reasons` reads the same blind (`honest_view.py:171-173`); `ObsCompat` copies blind columns (`obs_compat.py:206`) but no F column |
| **Gate J** | Same place; must run **before** `score_bounds` builds a Scorer (`honest_view.py:113`) | `any(c.face_down for c in game.jokers)` (CardView `face_down`, `wheel/core/views.py:37,63`). Public. | the base encoder already blanks face-down joker rows (`obs.rs:931`); `rust_shop_view.encode_joker` `:137-139`; AO reads joker facing at shop exit only |
| **Gate J restructure** | `features_from` returns before the gaps when `scored is None` (`hand_features.py:142-143`); `compute_honest_menus` returns before `menu_hidden` (`honest_view.py:150-151`). v2 needs **new** functions that write gaps and `menu_hidden` with scores off | hand (face-up), table | `features_from` is also the legacy pass (`:169`) and `test_rs_feat_support`; `compute_honest_menus` is called positionally by `tests/test_native_W2.py` |
| **Fail-closed raise** | `_augment_honest` entry, after gate F | `any_phase_hand(live)` (every phase): any `face_down` while F is off. Hand only: deck and discard CardViews always read `face_down=False` (step1 facts A and the addendum) | `hide_in_base_obs` `:89-90`, `compute_honest_features[60]` `:127,132` |
| **F zeroing L3: tallies** | New `deck_features_v2`; or zero `f[28:45]` after `features_from` in a v2 `compute_honest_features`, `honest_view.py:131` | under F: nothing (zeros); `f[45]` (pile size) kept | `deck_features` is shared with the legacy pass (`hand_features.py:141`) |
| **F zeroing L3: proximity [227:229], outs [230:232]** | Post-encoder scatter in a v2 `hide_in_base_obs` | under F: nothing; `[229]` kept | `ObsCompat._rebuild` writes 6-9, 13, 14, 18-21, 122-132, 226, 234 (`obs_compat.py:75,252,256-277`): **no overlap** with 159-211 or 227-232 |
| **F zeroing L4: histogram [159:211]** | Same scatter | under F: zeros | nothing in our layer reads it |
| **F: discard channels off** | New `compute_discard_menu_v2`, guarded before any work | gate values only | |
| **L1: one public card key + seed** | New v2 discard function. Today's draws index `list(game.deck)` in pile order (`discard_menu.py:105,119`), seeded by `_state_seed` (`:58-61`, `:109`) | Key from CardView: `rank`, `suit` (absent for Stone), `key` (enhancement), `edition` (a string on CardView), `seal`, `debuff`, `ability["bonus"] + ability["perma_bonus"]` (`wheel/core/views.py:18-44`). CardView has no `times_played`. Never `sort_id`, raw `ability`, or `front` | LH has its own key: `lookahead_hand_rule.canonical_key` `:83-88` (rank, suit, center, seal, edition, then **the whole card JSON minus sort_id**, which includes base, `times_played` and `suit_nominal_original`). `rust_baselines.Lookahead.draw` `:323-327` indexes whatever deck it is given |
| **L1 trial boards** | `best_low` `discard_menu.py:69-79` builds `Scorer(live, hand=list(hand), view="discard")`; sort_ids stay private handles (`rust_score._sid`, swap `:553-557`) | the board deck stays in real order (`:557`) | **To verify on the Mac:** a play's total never reads pile order. Blue Joker reads only the pile count; `preview_play` steps a clone that also draws afterwards |
| **Gate F on with no face-down card** | Today the face-down count gates only the [232] scatter (`honest_view.py:90`) and the discard menu (`discard_menu.py:97`). **Trap:** F is on with zero face-down cards (The Wheel at deal, The Fish before a play, the post-disable states; step1 facts A, B). The v2 F scatter needs its own entry, not the face-down guard | | |
| **L5: hand and pack card rows** | v2 scatter on `obs["hand_card"]` / `obs["pack_card"]` next to `hide_in_base_obs`. Copy the arrays first: `hide_in_base_obs` copies (`:93`), but `CompatGymEnv(copy=False)` hands out shared buffers (`gymnasium_wrapper.py:478-485`; used in `tests/test_rs_harness.py:227`) | `CardView.key == "m_stone"` and `not face_down`, from `any_phase_hand` / `Game.pack_cards`. Rows < 8 / < 5 | none in our layer read `hand_card` |
| **L5: shop CARD rows** | v2 encoder or post-scatter in `rust_shop_view.describe` `:361-362` | `card.center_key == "m_stone"` (adapted) | `shop_view.encode_playing_card` (the 42404f6 record), `tests/test_rs_shop_view.py` (bit-for-bit) |
| **L5: tallies** | `deck_features_v2` skips a rank/suit for Stones (`_rank_suit` `hand_features.py:118-122` reads `c.rank`/`c.suit`, which a Stone CardView keeps) | deck CardViews | as above |
| **L5: histogram** | Recompute `[159:211]` from `game.discard_pile` (`wheel/core/game.py:262`) over non-Stones, cell = suit_index*13 + rank-2 (`obs.rs:760-768`). **Do not clear only the Stone's cell**: a non-Stone with the same (suit, rank) also sets it | discard pile | |
| **L5: draw gaps [26:28]** | `features_from` calls `draw_gaps(hand)` (`hand_features.py:159`) with the face-up adapted hand (`honest_view.py:130`). v2 needs a new `draw_gaps_v2`; never edit `hand_combos.draw_gaps` | face-up non-Stones | `draw_gaps` is pinned by source text (section 5) |
| **L5: proximity, outs target** | Port `analyze_draws` (`ana.rs:286-358`) and outs (`obs.rs:801-834`) to Python with a Stone treated like a baseless card (`ana.rs:299` `continue`). Outs numerator excludes Stones; `n = deck.len()` keeps them. Any Python re-port of proximity, outs or the histogram must be bit-equal to the encoder on every state with no Stone and F off (H3), float64 then float32 as `obs.rs` does | face-up hand, pile | the encoder's `[211:226]` hand types and base score are already Stone-safe (Stones never group) |
| **L5: column 13** | Section 1 | | |
| **L5: candidate policy, plays** | New `structural_combos_v2` in `hand_combos.py`, selected in a v2 `score_bounds` (`honest_view.py:117`) and in a v2 `best_low` (`discard_menu.py:74`) | board hand (face-up, visible order) | `structural_combos` callers on this route: `honest_view.py:117`, `discard_menu.py:74`, `hand_features.score_structural` `:112` (legacy), `rust_baselines.Lookahead` `:331,343`, `rust_scripted_shop.py:41` (shop C valuation), `rust_deck_value.py:43`, `rust_hand_pool.py:34`; plus `tests/test_rs_score_cards.py`, `test_rs_baselines.py`, `test_rs_score_api.py`, `test_rs_feat_ported.py`, `test_rs_score_nopeek.py` |
| **L5: candidate policy, keep sets** | New `keep_sets_v2`, selected in the v2 discard menu (in place of `discard_menu.py:111`) and in LH v2 nodes (`rust_baselines.py:366`) | hand | `keep_sets` callers: `discard_menu.py:111`, `rust_baselines.py:57,366`, `proto_discard_feature.py`; pinned by `test_native_D_keep_sets.py` (`native/crates/balatro_native/tests/data/d_keep_sets.json`), `test_rs_score_cards.py:144-156`, `test_rs_discard_gate.py`, `test_rs_lookahead.py`. Today's padding rule: `hand_combos.py:115-117` |
| **L5: preview suppression {Vampire, Midas Mask}** | v2 `score_bounds` (scores off) and the v2 discard menu (off), before any Scorer | board jokers' `key` (public under J off; under J on, everything score-derived is off anyway); Stone in hand or draw pile. **Plan-level trap:** under gate F the pile is not public. Counterexample: a Stone dealt face down and then discarded face down sits in the discard pile, so "Stone in the pile" (or the pile plus face-down hand cards) differs from "Stone still undrawn", and the gate value leaks which happened. Under F only the full playing-card set (deck + hand + discard + play) is public, so under F the suppression test must read that set | LH v2 step-aside uses the same rule (plan section 3) |
| **L6: times_played** | hand_card / pack_card col 11 scatter; shop row col 54 (`rust_shop_view.py:118,130`) | none | LH key (`canonical_key` dumps the whole dict) |
| **S9 table seed** | `compat_env.py:217-218` | v2: a fixed constant, not the deal | Section 4 |
| **Legacy pass under v2** | `_augment` legacy branch `hand_features.py:249-253` (`score_structural`, `compute_features`, `compute_menu`) carries the same Stone and pile leaks and has no v2 path in the plan | | Recommend: v2 with `honest=False`, or with no HandSummaryWrapper at all (a shop-only stack), raises at construction. Otherwise the base-obs scatter never runs |

Discard-menu v1 guards that v2 keeps: memo `discards_left` (`discard_menu.py:92`, `_memo_value` `:82-86`), any face-down
card returns zeros (`:96-98`), a clearing play returns zeros (`:100-102`), an empty deck returns zeros (`:106-107`).

## 4. S9: how `_np_rng` is seeded and who consumes it

- Construction: `self._np_rng = np.random.default_rng()` (OS entropy), `compat_env.py:192`.
- Seeded reset: `default_rng(seed)`, `:217-218`. An unseeded reset keeps the generator object (pinned by
  `tests/test_rs_seams.py:92-95`). `seed` is the deal (`evaluate.py:57` `env.reset(seed=seed_offset + k)`,
  `rust_scripted_shop.py:1044` `env.reset(seed=seed)`). Upstream `super().reset(seed=seed)` also reseeds its own
  `self._rng = Xoshiro256(seed)` (`wheel/env/gymnasium_wrapper.py:342-343`). That stream is dead on our path: upstream
  reads it only in its own `_enumerate_actions` (`:540,561,569`), which `CompatGymEnv` overrides.
- Consumers: `_enumerate_actions` `:269` (`rng = self._np_rng`) feeds `_card_actions` `:300,315`, which calls
  `_subsample` `:102-103`; the whole-table budget `:323-324`. `table_for_game` `:341-354` swaps it out and restores it
  (test and diagnostic tool). `rust_scripted_shop.isolation_state` `:963-976` reads its state. The native port mirrors it
  (`native_vec_env.py:96-100` `np_rng_state`; `native/.../tests/E_fixtures.rs` header: a seeded reset is
  `default_rng(seed)`).
- **Open question for the plan, not decided here:** what v2 does on an **unseeded** reset. Training uses unseeded resets
  after the first, and today the stream carries over. Plan section 2 says "a fixed seed per game reset". Today only a
  seeded reset reseeds. The trainer flag (plan section 5) makes this live at the next training pass.
- **Other code that reuses the deal seed (not the table RNG):**
  - LH: `self.look.rng = np.random.default_rng([self.deal, k])` (`lookahead_hand_rule.py:182`) and
    `rng_context("independent", seed_base(deal, k))` (`:183`, `seed_base` `:106-107`). Plan section 3 replaces both.
  - Scripted shop C: `ShopController._valuation` seeds `Valuation(..., seed=episode_seed*100 + visits)`
    (`rust_scripted_shop.py:640`). The valuation copies deck + hand + discard and **flips face-down cards to front**
    (`:135-139`), uses `default_rng(seed)` (`:142`), and NOPEEK seeds from `seed_base` (`:149`). The only callers of
    `_valuation` are `_decide` `:698` and `_decide_pack` `:829`, both reached through `act`, which returns None unless
    `self.scripted` (`:653-654`), and the shadow `:935`. `ARMS["A"]` (`:46`) and `ARMS["AO"]` (`:68`) have
    `scripted=False, money=False`, so
    **arms A and AO never build a Valuation**, except the shadow shop C in the offers check (`shadow_offers` `:897`,
    `offers is not None` `:1046-1049`), which is diagnostic and never acts. Pack value `default_rng(seed)` `:391`; deck
    valuation `:811` (shop C only).
  - `HandModel.start`: `look.rng = default_rng(seed)` (`:997-999`), the scripted hand player and not the network arms.
  - AO: `jor.fire(env, rw, seed, ...)` (`:1139`) uses the seed in log rows and assertion messages only
    (`joker_order_rule.py:356-415`). `board_ctx` reads public counts (`:178-189`).

## 5. Tests that pin v1, and what each needs

How each one pins: **ST** source text, **RD** recorded data (42404f6 or earlier Python records), **MP** monkeypatching
module attributes (the dispatch must still look the name up at call time), **LS** lockstep against native, **BH**
behaviour.

| Test | Pins | How | Needs under v1 |
|---|---|---|---|
| `tests/test_rs_score_cards.py:144-156` | bodies of `structural_combos`, `draw_gaps`, `keep_sets` in `hand_combos.py` equal the frozen `~/.t3/worktrees/balatro_rl/pre-rust-port/scripts/{hand_features,baselines}.py` | ST (`ast` def-to-end) | new v2 functions **beside** them, bodies untouched; the frozen checkout must exist on the Mac (the test fails, it does not skip) |
| `test_rs_score_cards.py:159-240` | combos, gaps, keep sets on every 2.1/2.2 state | RD | unchanged helpers |
| `tests/test_native_D_keep_sets.py` | `keep_sets` equals the vectors file the Rust test reads | RD + native | unchanged |
| `tests/test_rs_discard_gate.py` | `compute_discard_menu`, `_state_seed` key parts, every `rng.choice`, `keep_sets`, `best_low`, NOPEEK order vs 42404f6 traces | RD + MP (through `test_rs_feat_support.py:375-438`, which swaps `dm.np`, `dm._state_seed`, `dm.keep_sets`, `dm.best_low`, `dm._low_total`) | the v1 path still calls `np.random.default_rng`, `_state_seed`, `keep_sets`, `best_low`, `_low_total` **through the `discard_menu` module globals**. A dispatch table bound at import time would skip the shims silently |
| `tests/test_native_W2.py:181-204` | `discard_menu._state_seed` (MP), `compute_honest_features` / `compute_honest_menus` called positionally | MP + LS | v1 signatures unchanged; v2 knobs keyword-only with v1 defaults |
| `tests/test_rs_honest_gate.py`, `test_rs_honest_facedown.py`, `test_rs_honest_ported.py`, `test_honest_view.py` | the honest keys (`hand_summary` 61, `menu`, `menu_high`, `menu_hidden`, `global`, `hand_card`) vs 42404f6; the [232] scatter and its control (`test_rs_honest_facedown.py:141`, MP); [60] in every phase | RD + MP | v1 `_augment_honest` unchanged |
| `tests/test_rs_feat_ported.py`, `test_rs_feat_legacy` (A gate), `test_rs_feat_support.py` | the legacy pass, `_scored` contents, the score check, K2 (one hand read per step) | RD + BH | legacy branch untouched; any v2 extra `Game.hand` read goes through `hand_view()` (else K2 breaks for v2 only) |
| `tests/test_native_O_ref.py:148` | records `env._scored` | RD | `_scored` installed as today under v1 |
| `tests/test_rs_score_saved.py` | scorer `saved` and exact cases | BH | |
| `tests/test_rs_discard_recipe.py` | `discard_fixture.py` output vs `tests/fixtures/discard_menu.pkl` (42404f6, 6cf8a0b), bit for bit | RD | |
| `tests/test_run10_recipe.py`, `test_rs_score_nopeek.py` | menu purity, NOPEEK sequence vs 42404f6 trace | RD + BH | v1 takes the same number of NOPEEK seeds (one per Scorer build, one per `best_low`) |
| `tests/test_native_C_dict_route.py` | `score_bounds` on the dict route vs fixtures | RD (`NOBS_FX_DIR`) | |
| `tests/test_rs_seams.py:92-95` | seeded reset = `default_rng(seed)`; unseeded keeps the object | BH | v1 reset untouched |
| `tests/test_native_base.py:45-56`, `test_native_E_live.py:57-78`, `test_native_E_inject.py:76-95`, `native/.../tests/E_fixtures.rs` | table RNG state per step, Python vs native, from `default_rng(seed)` | LS + RD | v1 reseeding untouched |
| `tests/test_rs_aura.py`, `test_shop05_bell_guard.py:49`, `test_rs_run_wrapper.py:67`, `test_rs_players_support.py:105`, `test_rs_p1_replay.py:53`, `test_shop_offers.py:48` | set or read `_np_rng` directly | BH | the attribute name and type unchanged |
| `tests/test_rs_shop_view.py` | `rust_shop_view.describe` rows vs 42404f6, bit for bit | RD | `encode_playing_card` unchanged under v1 |
| `tests/test_rs_lookahead.py`, `test_rs_players_support.py:186-253` | Lookahead nodes vs 2.2 records; MP of `RB.keep_sets`, `RB.Lookahead.*` | RD + MP | LH v2 helper injection must leave the module-name lookups in the v1 path |
| `tests/test_shop07_lh.py` (16 tests; seeding `:261`, `seed_base` `:54`, deck order `:161`, face-down `:198`), `test_shop07_ao.py` | LH/AO v1 | BH | LH VERSION 1 path untouched |
| `tests/test_shop08_parity.py`, `test_shop08_eval.py`, `test_shop08_layer.py`, `test_shop08_a5.py` | Python vs native lockstep on `evaluate.make_env(..., shop_swaps=...)`, AO in `play_seed` | LS + BH | both routes default to v1 |
| `tests/test_native_spaces.py` | observation spaces Python vs native | LS | v2 adds no key and changes no shape |

## 6. H7: `_scored` and other state a pure re-read could change

- `_scored` installed: `hand_features.py:250` (legacy), `:334` (honest). Read: `_pending_check` `:266-283`, called at
  the start of `step` `:318`, before the env steps. Then `_record_check` `:285-315` writes `info["score/*"]`. Script
  consumers: `evaluate.run_panel` `:66-68`, `rust_scripted_shop.py:1215` (row fields `score_*`). Tests:
  `test_native_O_ref.py:148`. **Gates and v2 candidate sets change `_scored`, so they change the `score/*` counts in
  result rows.** Blast radius outside the observation: expected for v2, but say so in the readout.
- Other wrapper state written by an `_augment` call (a "pure" re-read that calls it is not pure):
  - `ShopActionsWrapper.over_cap[phase] += 1` (`rust_shop_view.py:405-406`), reported at episode end (`:421-423`).
  - `CompatGymEnv.hand_reads` (`compat_env.py:211`) increments when the per-step memo is empty. Idempotent within a
    step; a re-read after `invalidate` counts.
  - `StateCache._state` (`balatro_wrappers.py:168-172`) and the module-global `snapshot_of` memo
    (`rust_shop_state.py:318-330`): caches keyed by identity, harmless.
  - `rust_score` NOPEEK counter: `take_seed()` advances it **in independent mode** (`rust_score.py:154-158`; one per
    Scorer build `:530`). Evaluation runs in copy mode (default), where nothing advances. LH switches to independent
    mode inside `rng_context` and restores it (`lookahead_hand_rule.py:183`). In independent mode, v2 gates change how
    many Scorers are built and therefore every later seed.
  - `DiscardsLeftMemo`: only `before_step` writes it (`hand_features.py:321`, `rust_view.py:164-168`); `reset`
    clears it (`:263`). `compute_discard_menu` reads it (`discard_menu.py:92`). A pure read cannot change it.
  - `ObsCompat`: only `CompatGymEnv.reset`/`step` write it (`compat_env.py:220-222,248-249`); `_augment` never calls it.
    But `apply` writes `obs["global"]` in place, and `_reroll_rule` calls `game.to_dict()` (`obs_compat.py:242`).
    Re-calling `apply` is not pure.
  - `_np_rng`: only `_enumerate_actions` draws from it. Nothing in `_augment` touches it.
  - In-place obs edits: `ObsCompat.apply` edits `obs["global"]`; `RunWrapper._last_obs` (`balatro_wrappers.py:327,376`)
    is the base obs, returned on a dead end (`:368`) and re-augmented. A v2 scatter must copy every array it edits.
  - **Stale memos make H1 counterfactuals vacuous.** After an in-place state edit (`debug_set`, `replace_state`), three
    memos still return pre-edit data until invalidated: `CompatGymEnv._hand_memo` (`compat_env.py:210-213`, cleared only
    in `reset`/`step` `:219,232`), `StateCache._state` (`balatro_wrappers.py:161-172`) and the `snapshot_of` memo
    (`rust_shop_state.py:318-330`). `_augment` also reuses the base obs the encoder built before the edit. An H1 pair that
    edits the game and re-reads without clearing all four, and without re-encoding the base obs, compares old data with
    old data and passes.
- Monkeypatch targets the v1 path must keep reaching through module attributes: `test_rs_discard_gate.py:108`
  (`rust_score.take_seed`), `:157` (`discard_menu.best_low`); `test_native_W2.py:202,204` (`discard_menu.best_low`,
  `discard_menu._state_seed`); `test_rs_honest_facedown.py:109` (`honest_view.any_phase_hand`), `:147`
  (`honest_view.hide_in_base_obs`); `test_rs_feat_support.py:382-438` (assigns `dm.np`, `dm._state_seed`, `dm.keep_sets`,
  `dm.best_low`, `dm._low_total`). `_augment_honest` imports from `honest_view` and `discard_menu` inside the function
  (`hand_features.py:331,339`). The `honest_view` patches work only while that late lookup stays.

## 7. Hidden traps the plan does not name

1. **Hand order encodes hidden base and private ids** (Mac probe; static reading of `flow.rs` only). The engine
   appears to sort the hand by `get_nominal` after a draw (`flow.rs:246,356-390`). That key includes a Stone's hidden base (Stones sort last, ordered by hidden suit, then rank),
   the hidden rank of face-down cards, `suit_nominal_original` and `sort_id` (`card.rs:247-257,928-932`). Row position is
   in every `hand_card` row (col 12) and in the action table. The real game shows the same order, so it is arguably
   public, but the plan treats "visible order" as neutral (Stone keep priority, column 13 ties). Two consequences: H1
   fixtures that change a Stone's base or exchange a face-down card must not re-sort the hand, and the disclosure should
   name this order as residual information.
2. **Column 13 reads `sort_id` and `suit_nominal_original`** through `get_nominal` ties (section 1). This is an L6-type
   channel in the base encoder, in hand rows and **pack rows** (packs are unsorted). It is not covered by "zero column 11".
3. **`suit_nominal_original` and `sort_id` in LH's key:** `canonical_key` dumps the whole card dict without sort_id
   (`lookahead_hand_rule.py:86-88`), so `base.suit_nominal_original`, `times_played` and Stone bases order the deck.
   Plan section 3 covers this, but `suit_nominal_original` is not in its list.
4. **The engine's High Card scoring pick reads `get_nominal`** (`scoring.rs:131-141`, `hand_eval.rs:356-371`), so it
   reads a Stone's hidden base. Plausibly harmless, since a Stone always scores and a tie between identical copies
   changes no total. Add it to the step-4 audit list.
5. **Hand rows are capped at 8** (`balatro_spec.py:36-38`; `gymnasium_wrapper.py:501-504`), and `rust_scripted_shop`
   counts hands over 8 (`:1131-1133`). Scatters index rows < 8. Column 13 must be computed over the whole hand.
6. **`StateCache.hand` is empty outside hand play.** `pack_opening` hands, Stones in them and the terminal hand need
   `any_phase_hand`.
7. **The face-down guards are narrower than gate F**: `honest_view.py:90` and `discard_menu.py:97` (section 3).
8. **Suppression-gate leak under F** (section 3, L5 suppression row).
9. **Shop C valuation flips face-down cards and reads Stone bases** (`rust_scripted_shop.py:135-141`), with deal-seeded
   RNGs. Not on arms A and AO. The scripted arms (`scripted=True` in `ARMS`, `rust_scripted_shop.py:46-69`) and the
   shadow offers check still read hidden state; label them if they are used.

Checked and clean (not observation channels): `shop_search_rule.py` (no reads of combos, deck, Stone, facing,
`times_played` or seeds); `balatro_wrappers.py:317` and `rust_shop_view.py:231` read `sort_id` only as a handle (the
shop08 swap pair, consumable membership); `joker_order_rule.py:178-189` `board_ctx` reads public counts, and its
`sort_id` reads (`:197`, `:379-415`) identify jokers for its swaps.
10. **`menu_hidden` and gate J:** `compute_honest_menus` writes nothing when `bounds is None` (`honest_view.py:150`), and
    `score_bounds` returns None outside hand play or with no hand. The v2 rewrite must keep `menu_hidden` while J is on
    without inventing it outside hand play.
11. **`deck_features` runs in every phase** (`hand_features.py:141` precedes the `scored is None` return). F zeroing must
    cover the terminal `game_over` observation, where F stays on (step1 facts A).

## 8. The one fact v1 safety depends on, and how to prove it on the Mac

**Fact:** with `obs_version` unset or `"v1"`, each reset and step makes the same calls into today's v1 functions (the
module globals in `discard_menu`, `hand_combos`, `honest_view`, `hand_features`, `rust_shop_view`, `compat_env`), in
the same order and with the same arguments. It draws the same values from `_np_rng`, the NOPEEK counter and the discard
`default_rng`, and writes the same wrapper state as 79fe2c2.

**Proof by running code (Mac, official-wheel venv):**
1. A recorder over `evaluate.make_env(honest_menu, discard_menu, actions=640, shop_actions)` (the shop04c stack) and over
   `rust_scripted_shop.play_seed` arms A and AO, on non-panel deals. Record per reset and step: sha256 of every obs key,
   the table, `RunWrapper.action_masks()`, the `info` dict (`score/*` included), `game.state_hash()`,
   `_np_rng.bit_generator.state`, the NOPEEK counter value, `DiscardsLeftMemo.value`, `ShopActionsWrapper.over_cap`, and
   `hand_reads`.
2. Run it on a clean clone at 79fe2c2, then at the build commit twice (flag unset, flag `"v1"`). Require byte equality.
   The deal set must include an oversized table (a 9+ card hand, or a targeted pack above the budget), each of the four
   face-down bosses, a Stone in hand, deck and pack, and an Amber Acorn state.
3. Negative control: the same recorder with `"v2"` must differ on at least the Stone and face-down deals. A recorder that
   cannot see a difference proves nothing.
4. The existing suites from section 5 (H4), including the MP-based recording tests. Assert their shims recorded more
   than 0 calls, so a dispatch that bypasses the module globals fails loudly.
