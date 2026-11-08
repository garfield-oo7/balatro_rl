# Advisor plan: the move from jackdaw 42404f6 (Python engine) to Rust jackdaw 0.2.3

Written 8 Nov 2026, about 23:00-23:45 SGT, by a fresh Claude Fable advisor (Fable 5.1) that took no part in the facts.
Input: `notes/decisions/jackdaw_rust_upgrade_facts.md` and its raw outputs (`rust_upgrade_023/`), the 31 Oct no-go
(`advisor/rust_port_decision.md`), the last pin upgrade's facts and plan (`jackdaw_upgrade_facts.md` sections 6-8,
`advisor/jackdaw_upgrade_plan.md`), `handoff.md`, `shop03_plan.md`, owner round 4, the Spectral answers
(`notes/research/spectral_questions.md`, commit f815768), `spectral_cards.md` section 3, notebook entry 37, the
project code named below, and the upstream source at `upstream/dev` (read only). Diagnostics run: about two minutes
on two cores (`taskset -c 6,7`, load 0.4-3 on the box), game seeds `ADV*` only, nothing written but this file.

The owner has decided the direction (8 Nov): **move to Rust jackdaw, port everything, replay the baselines; Spectral
work after.** Owner rules in force for the port (8 Nov, through the coordinator): the port is **one-to-one** (same
behaviour) except the **listed Rust rule fixes** and the **Aura target improvement**, proven by parity checks; every
stage (plan, each ported module, each parity check) is reviewed **in parallel by GPT-6.1-Sol and Claude Opus 5.5**
and passes only when both agree; `main` switches to Rust only after the full port passes. This plan is shaped for
those rules. It asks how, not whether.

## Decision needed

1. **When?** (a) Run shop03 on 42404f6 now, port in parallel (code stages on 1-2 cores), replays after shop03 closes;
   (b) cancel shop03, first experiment on Rust. **Recommend (a).**
2. **Hypothetical states:** (a) the empty-hand board route (snapshot per board, `clone` + `debug_add` + `preview_play`
   per hand, no upstream change); (b) snapshot per hand (ms each); (c) wait for an upstream hand setter. **Recommend
   (a)**, confirmed by the Stage 0 spike on shop C's real sampling.
3. **Honest-menu bounds without upstream RNG modes:** (a) interim: exact where the board has no random effect, one
   independent draw plus a `menu_random` flag where it has, `menu_high` = `menu`, a listed difference, true bounds as a
   new recipe when upstream ships the modes; (b) block Stage 2 until then. **Recommend (a); needs your explicit approval.**
4. **Which trained recipes are rebuilt (networks cannot be replayed):** (A) the whole chain, about 80-120 box-hours;
   (B) the shortest chain to today's recipe (run07 from scratch, teacher data, gapw01's clone, ft01's fine-tune,
   shop01b's head, shop02, shop03), about 30-40 box-hours. **Recommend (B).** Scripted players replay exactly in both.
5. **Scope cuts and naming:** cut shop C stage 2 (C2/C2s/D2), C3's deck valuation, the legacy observation path,
   `proto_discard_feature.py`, `nopeek_check.py`, `bounds_field_check.py` (kept in history, named in the entry); name
   data and fixtures by version (`data/jackdaw_0.2.3/`, `tests/fixtures/0.2.3/`). Cut and version names / keep.
   **Recommend cut and version names.**
6. **Upstream (owner as garfield-oo7, council-reviewed before filing):** (a) now, an issue for `preview_play` RNG modes;
   (b) after the freeze, the Aura PR; (c) after the port, runtime `GymEnv` table options and a `set_area` setup op.
   **Recommend (a) and (b) now, (c) later.**

### Reasons

1. The code stages need one or two cores and their own venv, not the box; shop03 is about a day of box time and gives
   the last comparable 42404f6 answer to "does unfreezing hand play help". Section 2.
2. Measured tonight: about 35 us per sampled hand with a preview against about 1.4 ms on the Python engine; the ms cost
   is per board, a few per shop visit. Section 3.
3. `Scorer.bounds` (lowest and highest score the real play can give) cannot be computed on 0.2.3; the interim keeps the
   exact score wherever today's menu is exact and loses the "contains the real score" guarantee only on random boards.
   Every network retrains, so no trained network meets a changed definition. Section 3.
4. The logits are per table index and the table is version 2; the deals differ. Option B gives the trained reference
   (run07's recipe) and the current line's recipe with one pre-registration per step. Section 6.
5. The cut arms measured no gain and were never carried to 42404f6; `jackdaw_commit()` reads `direct_url.json["vcs_info"]`,
   which a wheel install does not have (verified), and a release is the unit upstream promises "plays the same runs"
   for. Sections 1 and 7.
6. (a) restores true bounds and per-hand independent rolls; (b) is the owner's rule for Aura; (c) would return us to the
   Rust fast path (9x on random play) and microsecond boards. The port depends on none of them. Section 10.

## 0. What changed tonight, in plain language

The 31 Oct no-go rested on one number: a "what if the hand were these cards" state cost about 1.8 ms on Rust against
about 70 us on the Python engine, because no call sets the hand. The 8 Nov facts confirm the API has not changed. But the
facts, like the 31 Oct measurement, timed the wrong unit. Our valuation does not need a fresh hand *state* per sample; it
needs a fresh *hand* on a fixed *board*. On 0.2.3 that splits into two costs:

- **Per board** (a joker set, hand levels, a neutral blind, the deck): export the live game's snapshot, empty the hand,
  edit the jokers and blind, reseed the random-effect RNG streams, load it into a clone. Measured here: **1.5 ms**
  unseeded, **3.0 ms** with reseeding (2 cores, load 0.4-3). Shop C values a few boards per shop visit.
- **Per sampled hand**: `clone()` the board (1.6 us), `debug_add("H_A", enhancement=..., seal=..., edition=...)` for
  each card (about 2 us each; it does not touch the RNG streams), then `preview_play(combo)` per structural combo
  (16-35 us). Measured: **17 us** for clone plus eight cards, **35 us** including one preview; the score of a refilled
  hand equals the dealt hand's (120 = 120), a different hand on the same board scores as its own cards (Straight Flush
  9,777), enhancements and seals come through (`m_glass`, Red seal).

So a hypothetical state costs about **100 us** with the 4-5 previews shop C makes per state, against about **1.4 ms** on
the Python engine (70 us copy + 4.5 x 310 us), without any upstream change. The 31 Oct "go" condition 1 is met by a route
nobody had tried. Everything else the facts say stands: the Python engine imports are gone, `raw_state` is gone, the
action table is version 2, the Rust fast path ignores our table patches, every network retrains, no panel number pairs
across the move.

Two gaps the spike found, both solvable and both parity-harness items (section 3): the board's RNG must be reseeded for
every stream a preview rolls (a real play on a board with Bloodstone, Misprint, Space Joker, Lucky and Glass cards
touched `bloodstone`, `misprint`, `space`, `lucky_mult`, `lucky_money`, `glass` and four round-keyed streams), and the
board must keep the **live deck**, not the whole composition (Blue Joker on a composition deck scored 120 against the
real 104; on the live deck 104, exact).

## 1. Scope: what moves, what is cut, what is a listed difference

**Moves (in port order; sizes from `wc -l`):**

| Layer | Modules | Lines | What changes |
|---|---|---|---|
| Env | `balatro_wrappers.py` (308), `evaluate.py` (135), `train_ppo_baseline.py` (407), `shop_in_loop.py` (128), `sim_smoke.py` | about 1,000 | `raw_state` -> `Game` reads; the adapter seam (section 4); idle, Bell and dead-end masks over the Rust mask; win detection via `game_state(game).won` |
| Scoring | `pure_score.py` (355) -> `rust_score.py` (new) | 355 | `Board` (snapshot-built, reseeded) and `Scorer` (clone + `debug_add` + `preview_play`); `bounds` replaced by the interim of decision 3; `score_guard` becomes a `state_hash` check |
| Menus | `hand_features.py` (326, honest pass only), `honest_view.py` (160), `discard_menu.py` (113) | about 600 | scores from `Scorer`; face-down hiding by a board with those cards removed (only when a card is face down); `hide_in_base_obs` from `observation_buffer()` of that board |
| Shop views and heads | `shop_view.py` (162), `shop_head.py` (183), `slot_head.py` (126) | 471 | rows from `Game` views (`CardView.key`, `cost`, `sell_cost`) + `center_key_id`; the encoder sub-rows (`encode_joker` etc.) rebuilt from `observation_buffer()` of the live game, or dropped in favour of the key embedding (a design choice for the Stage 3 review); types 21 and 22 masked (section 4) |
| Shop C | `scripted_shop.py` (1,204: arms A and C, stage 1, hand pool), `hand_pool.py` (112), `record_shop_labels.py` (175) | about 1,500 | `Valuation` over `Board`/`Scorer`; `spendable_dollars`, `can_afford` reimplemented (small; `Game.dollars`, debt rules from the data tables); events as today |
| Teachers | `baselines.py` (313), `train_bc.py` (445), `lookahead_shop_panel.py` (265) | about 1,000 | lookahead over `Scorer`; `evaluate_hand` replaced by `Game.scoring_cards` on the board clone (returns hand name and scoring positions) |
| Tooling | `reevaluate.py` (243), `build_results_page.py` (742), `machine.py`, `golden.py`, fixtures | about 1,000 | version names (decision 7); a new upgrade card (section 7) |
| Readouts | `failure_analysis.py` (482), `board_matched.py` (248), `run_endings.py`, `shop_log.py`, `shop_analysis.py`, `diagnose_*` | about 1,100 | after the core, as needed by the first Rust campaign's readouts |
| Tests | 25 of 40 files import jackdaw; 6 import `jackdaw.engine`; 18 read `raw_state` | 3,138 | behaviour tests ported; bit-identical Python fixtures (`tests/fixtures/42404f6/`) stay as the record and are not expected to hold; new fixtures recorded on purpose under `tests/fixtures/0.2.3/` |

**Cut (decision 5), kept in history:** `BoardSequence` and arms C2/C2s/D2; `deck_value.py`, `deck_precheck.py` (C3);
the legacy (non-honest) hand-summary pass; `proto_discard_feature.py`; `nopeek_check.py`; `bounds_field_check.py`
(its job moves into the parity harness).

**Listed differences from the Python behaviour (the only ones allowed by the owner's rule; each named in the entry):**
1. The 0.2.0 rule fixes (facts section 3; `notes/upstream/jackdaw_spectral_fixes.md` M1-M5 among them).
2. Action table version 2: `RerollBoss` (21) and `BuyAndUse` (22) exist and are **masked** in the core port; jokers
   reorderable (swaps are idle actions, masked as today); the 10-free-move cap and refusal truncation (never reached by
   our agents: idle actions are masked; the dead-end counter records any that occurs).
3. **Aura gets a choosable target** (owner, 8 Nov): one `UseConsumable` / `PickPackCard` action per editionless hand
   card, in hand play and inside Arcana or Spectral packs; the mask allows editionless targets only. Vanilla 1.0.1o:
   `c_aura` config `{}` (game.lua:575), `can_use` needs exactly one highlighted editionless card (card.lua Aura branch,
   about line 1512). Both engines' tables offer Aura as one untargeted action today (verified in the 0.2.3 venv:
   `consumable_target_info` = `(0, 0, False)`, default target `[0]`; the facts say 42404f6 does the same).
4. The honest menu's bounds on random boards (decision 3).
5. `preview_play` raises for a selection the rules refuse (Cerulean Bell's forced card, The Psychic's five cards);
   `score_hand` scored anything. Those slots are masked anyway; their menu value becomes 0 instead of a score.
6. Shop C's random-effect rolls: one reseeded stream state per board (all sampled hands on a board share the roll
   sequence) instead of Python's fresh `NOPEEK` seed per hand. Unbiased, higher variance for random-joker candidates;
   the number of reseeded boards per candidate set is a pre-registered parameter (default 1; each costs about 3 ms).

## 2. Stages, gates and the review rule

**Review rule (owner, 8 Nov).** Each stage ends with a written report under `notes/decisions/rust_port/<stage>.md`
(what was built, the parity table, the tests, the open items), reviewed in parallel by **GPT-6.1-Sol** (Codex, T3
`delegate_task`) and **Claude Opus 5.5** (Agent tool), each writing `notes/decisions/advisor/rust_port/<stage>_<reviewer>.md`.
The stage passes only when **both** say pass. A disagreement gets one reconciliation round (each reviewer reads the
other's note); if it stays, the owner decides. Plan freeze: this plan itself goes to both reviewers first. Decision log:
`notes/decisions/rust_port_campaign.tsv` (show-me-your-work).

**Isolation.** `.balatro` stays on 42404f6 until Stage 6; every port test runs in `~/.cache/jdvenvs/py-rust023` from this
worktree (`jackdaw-rust-upgrade`), so shop03's thread and the port never share an interpreter. Nothing of the port
merges to `main` before Stage 6.

| # | Stage | Builds | Gate (all required) | Box | Agent time |
|---|---|---|---|---|---|
| 0 | **Spike and freeze** (now) | (i) the empty-hand route on shop C's **real** sampling: replay 20 recorded shop visits from `data/jackdaw_42404f6/shop_baseline/run07_s1+shopC/` (boards, hands, combos as `Valuation` draws them) on Rust-built boards; count boards and states per visit; time per board and per state; (ii) the stream-coverage check (preview on a clone, diff `rng.streams` keys) on boards with every random joker and Lucky, Glass, Steel and Stone cards; (iii) tally boards (Blue, Steel, Stone Joker, Hiker) live-deck vs real play; (iv) the `won` flag at an Ante 8 loss (verified tonight: `Game.won` is True after losing the Ante 8 boss, `game_state(game).won` is False); (v) the 20-decision lookahead count; (vi) draft the upstream issue of decision 6a | one table "cost per hypothetical state by route, faithful yes/no/partly"; the board-count arithmetic replaces the 52,000-states forecast; both reviewers pass; the owner's answers to the questions above | 2 cores, about half a day | 1-2 days |
| 1 | **Env layer** | `balatro_wrappers.py` on Rust (section 4): the composition adapter, `RunWrapper` over `Game` with one state read per step, `_MASK_TABLE` rebound with `MAX_ACTIONS`, idle and Bell masks from `ActionMask.forced_card`, dead end, win via `game_state`, action counts; `evaluate.py`, `sim_smoke.py` | tests: mask invariants (idle types never legal, Bell keeps 99 of 218, no all-false mask), the stall episode, the dead end, "losing the Ante 8 boss is not a win", 640 slots with a table past 500; a 20k-step random smoke on both paths; a speed table (random play and the honest-menu env, one core, before/after); 2 reviewers | 1 core | 3-5 days |
| 2 | **Scoring stack** | `rust_score.py` (`Board`, `Scorer`, interim bounds, guard), honest menu, discard menu, `hand_features` honest pass | parity harness part A (section 5): the 2,357 golden-walk states transferred to Rust, scores and menus compared, every difference classified (rule fix / listed / bug); the state-transfer converter's own tests; the score check in play (`score/matches` against the engine on 300 non-panel games, mismatches only of the listed kinds); 2 reviewers | 1-2 cores | 1 week |
| 3 | **Shop C, lookahead, shop view, heads** | `scripted_shop.py` arms A and C, `hand_pool.py`, `baselines.py`, `shop_view.py`, `shop_head.py`, `slot_head.py`, `train_bc.py`, `record_shop_labels.py`, `lookahead_shop_panel.py`, `shop_in_loop.py`, `train_ppo_baseline.py` | parity part B: shop C's decisions on 100 transferred shop states (same visit, same offers) against the recorded Python decisions, differences classified; the lookahead's choice on 50 transferred hand states; the shop view's rows for the same states; a 30-game pilot of lookahead + C and greedy + C on game seeds 300000+; 2 reviewers | 2 cores | 1-2 weeks |
| 4 | **Tooling and version break** | `jackdaw_version()`, `data/jackdaw_0.2.3/`, `tests/fixtures/0.2.3/`, `reevaluate.py` (skips networks of other versions, says so), `build_results_page.py`'s new card, `requirements.txt` with the two wheel URLs (section 8), `machine.py` unchanged, `golden.py` | full suite green in `py-rust023` (ported tests) and still green in `.balatro` on 42404f6 (untouched tests); the page builds from fixture CSVs; 2 reviewers | 1 core | 3 days |
| 5 | **Scripted baselines replayed** (after shop03 closes) | random, greedy, greedy-discard, lookahead, greedy + C, lookahead + C on the 300 panel seeds; the step-0 panel for readouts | rows in `data/jackdaw_0.2.3/`; the entry's table (section 7); 2 reviewers of the report | 6 workers, about 2-4 h (forecast; Python took 6.2 h for the 4-arm step-0 panel) | 1 day |
| 6 | **Pin switch and merge** (the move's "done") | `requirements.txt` pin, `.balatro` rebuilt on both machines, worktree rebased, `main` fast-forwarded, notebook entry, README, page | the full port has passed (Stages 1-5, both reviewers each); suite green in `.balatro` on 0.2.3 on both machines; `jackdaw_version()` = 0.2.3; the owner has the URLs; both reviewers pass the final report | - | 1 day |
| 7 | **Retrain the chain** (decision 4; the first Rust campaigns, on `main`) | option B's recipes, each a pre-registration under `campaign_protocol.md`, each with its panel | the recipes' rows; "same recipe, Rust" comparisons unpaired; 2 reviewers per close-out | 6 workers, about 30-40 h (forecast) | 1-2 weeks elapsed |
| 8 | **Follow-on** (not the core) | Spectral v1's four env needs (section 9), the Aura upstream PR, decision 6c | own pre-registrations | - | - |

Stages 1-4 can overlap with shop03's training (the box has 8 cores; shop03 uses 6; the port uses at most 2 and no
panel). Stage 5 waits for shop03's close (no two CSV writers; `data/jackdaw_0.2.3/` is a new folder, but the box is
full). The "done" of the move is Stage 6: **the port has passed its parity gates, the six scripted players have rows on
0.2.3, main is on the wheel, and the entry is published.** The owner's rule "main switches only after the full port
passes" puts the switch after the parity stages and the baseline replay and before any training, so the retrain chain
(Stage 7) runs on `main` as ordinary campaigns with their models under `runs/`, not from a scratch venv in a worktree.
The owner's "every baseline replayed" is defined as: every scripted player replayed exactly (Stage 5); the trained
recipes of option B retrained (Stage 7); everything else recorded on its own version only.

## 3. The hypothetical-state route (decision 2) and the bounds interim (decision 3)

**Design.** `rust_score.Board(game, jokers=..., blind="bl_small", levels=..., deck="live", seed=...)`: `game.to_dict()`
(1.35 ms measured), set `areas.hand = []`, `areas.jokers` to the candidate set (joker cards copied from the snapshot's
own joker entries: a joker's `ability` dict travels with it, so scaling jokers keep their values), `blind` to the neutral
Small Blind at the ante (the snapshot's `blind` object is editable: `key`, `chips`, `mult`, `boss` verified), `game.hands`
left as the live levels (Planets already applied), add every stream a preview can roll to `rng.streams` with values
hashed from `(seed, key)` (import accepts new keys, verified), then `clone()` + `replace_state()`. Per hand:
`Scorer(board).total(cards, combo)` = `board.clone()`, `debug_add` per card (front, enhancement, seal, edition), then
`preview_play(combo).total`. `debug_add` appends in call order (verified: S_2, H_A, C_9 stay in that order), so combo
indices are ours; the hand size is not enforced (11 cards accepted), so stage-1 hands of `hand_size` cards and the
discard menu's drawn hands both work.

**Evidence (tonight, 2 cores, game seed ADVSPIKE, ante 3 boards):** board 1,478 us unseeded, 2,960 us reseeded; clone +
8 adds 17 us; + one preview 35 us; `preview_play` 16 us (no jokers, ante 1) to 35 us; refilled = dealt (120 = 120); a
live-RNG board previews exactly what the real play then rolls (12,646 = 12,646: the entry-20 leak, so reseeding is
mandatory); six reseeded boards gave six different totals (10,230, 4,983, 9,588, 4,530, 10,834, 4,983); the same board
twice gives the same total (listed difference 6). Blue Joker: composition deck 120 vs real 104; live deck 104.

**Forecast, to be replaced by Stage 0's count.** ft01's profile (ca0c061): shop C 136 s per 1,024 steps, 52,000 states,
228k scored hands. If a shop visit values about 10-20 boards (the recorded run07 + C panel shows 11.2 visits per game and
0.33 s of valuation per visit on 42404f6), the Rust cost is about 20 boards x 3 ms + 32 hands x 20 boards x 100 us =
60 ms + 64 ms = **about 0.12 s per visit against 0.33 s**, and inside training (where ft01 spent 79% in shop C) a
**3-5x** on the shop-in-the-loop recipes. The honest-menu recipes gain less than the 31 Oct 1.6-2x, which assumed the
Rust fast path: on the Python-table path the plain env step is about 145 us against 440 us on 42404f6, and the
per-decision menu work (about 30 previews plus one 185 us hand read) is the same order as today, so **about 1.2-1.6x,
measured in Stage 1**. These are forecasts; Stages 0 and 1 replace them.

**Gaps and how the plan closes them.**
1. *Stream coverage.* Pre-seed every stream a preview can roll. Stage 0 builds the list by diffing `rng.streams` before
   and after a real play on boards that hold every random joker and card kind; the list is a constant in `rust_score`
   with a test that fails when a preview on a seeded board creates a new stream key (that is the leak detector).
2. *Tallies.* The board keeps the live deck (Blue Joker exact). Steel and Stone tallies count all owned cards (deck, hand,
   discard); on the board the emptied live hand's enhanced cards are gone and the sampled copies are present, so a board
   with Steel or Stone Joker or Hiker is off by the difference. Stage 0 measures it on tally boards; if it exceeds a few
   chips, those boards go through the slow snapshot-per-hand path (rare: Steel Joker 0 buys in 20,000 games per entry 38).
3. *Roll correlation.* Listed difference 6, with the boards-per-candidate parameter.
4. *Face-down cards (honest view).* A board with those cards removed from the hand, built only when one is face down
   (the four bosses), 1.5 ms; its `observation_buffer()` gives the base observation without them (`hide_in_base_obs`).

**Bounds (decision 3).** No call rolls "every chance fires" or "none fires". Interim: when the board's jokers and the
hand's cards carry no random effect (`RANDOM_JOKERS`, Lucky cards, read from keys), `low = high = preview` as today; when
they do, `low = high = one independent preview` on the reseeded board and `menu_random[slot] = 1`. The honest menu's
`menu_high` therefore equals `menu` and the hand summary's [46:60] upper-bound numbers equal their lower-bound twins; every
network retrains, so no trained network meets a changed definition. The upstream ask (decision 6a) restores true bounds
as a new recipe later. The alternative of K reseeded boards per decision for a min/max is about 3 ms per board per
decision, ten times the honest-menu step: not for training.

## 4. The env layer and the action table (facts section 1.2)

Measured tonight (2 cores, random play, 6,000 steps, non-panel seeds): the Rust fast path **61,000 steps/s**; jackdaw's
**Python-table path 6,900 steps/s** (a composition adapter around `DirectAdapter`, not a subclass); the fast path with
the reads our wrapper makes per step (`env.game` clone, phase, ante, won, `hand` view) **5,400 steps/s**. The Python
engine's plain env was 2,269 steps/s on 42404f6 (entry 37). Primitive costs: `clone` 1.6 us, `action_mask` 0.3 us,
`observation_buffer` 0.8 us, `env_view` 1.6 us, `jokers` view 1.5 us, **`hand` view 185 us** (JSON), `legal_actions`
19 us, Rust `action_table` 49 us, `to_dict` 1,353 us.

**Recommendation: the Python-table path through a composition adapter, our table patches kept.** On that path
`BalatroGymnasiumEnv` reads `MAX_ACTIONS`, `CARD_COMBO_BUDGET` and `_card_actions` from its module globals at every
enumeration, exactly as 42404f6 did (`gymnasium_wrapper.py` on `dev`, lines 100-170, 512-570), so `set_combo_budget`,
`set_action_space` and `install_full_card_table` work unchanged; `install_fast_enumeration` stays a no-op (upstream
caches). The adapter is twenty lines: a class with `reset`, `step`, `get_legal_actions`, `game`, `done`, `won` that
delegates to a `DirectAdapter` (`isinstance(adapter_factory(), DirectAdapter)` is what selects the fast path; a wrapper
object is not a `DirectAdapter`). The live `Game` is `env._inner._adapter.game`, no clone per read. Cost: about 9x slower
than the fast path in random play, still 3x faster than today's engine; and the fast path would cost us the 640-slot
table, the 218-combo full blocks the slot head's `slot_layout` assumes, and the unfiltered Cerulean Bell table. An own
env over `Game` (`action_mask` + `observation_buffer` + our enumeration) is the deep-module version of the same thing and
the natural home for the Spectral needs; build it only if Stage 1's speed table shows the Python path limits a recipe.
Decision 6c (runtime options on `GymEnv`) is the upstream route back to the fast path.

**Verified tonight on that path** (composition adapter, `_jw.MAX_ACTIONS = 640`, `_jw.CARD_COMBO_BUDGET = 218`,
`_card_actions` replaced by the unfiltered one): `Discrete(640)`, and after `SelectBlind` an 8-card hand gives a
452-entry table with full 218-combo play and discard blocks; the mask is 640 long with 452 legal. So the patches are
honoured, not only implied by the globals. Random play with our table: 3,950 steps/s, but the box load jumped to 19
during that run (another project), so take the 6,900 figure above as the Python path's order and let Stage 1 measure.

**Required fixes on that path (facts corrections):**
- `_MASK_TABLE` is sized from `MAX_ACTIONS` at import (`np.tri(MAX_ACTIONS + 1, MAX_ACTIONS, -1)`, line 61) and
  `_output_mask()` calls the base env's own `action_masks()`, which indexes `_MASK_TABLE[min(n, MAX_ACTIONS)]`: with
  `MAX_ACTIONS` rebound to 640 and a table **past 500 entries** that is an `IndexError` inside `reset`/`step`. The short
  walk tonight never built a table past 500 (452 after the deal), so the error is latent, and it fires exactly in the
  states the 640-slot table exists for (tables past 500: about 0.24% of run07's steps, `failure_analysis.py`). 42404f6
  has no `_MASK_TABLE` (verified: no occurrence in the 42404f6 venv). `set_action_space` must rebind `_jw._MASK_TABLE`
  too; the facts' "not a blocker" is wrong. One line plus a test that forces a table past 500 (Stage 1).
- **One state read per step.** `RunWrapper`, `HandSummaryWrapper` and `ShopActionsWrapper` each read `raw_state` today.
  On Rust, `phase`, `ante`, `won`, `dollars` are 0.5 us properties, but `hand` is 185 us. The wrapper reads the hand once
  per step into a shared per-step cache (and only in hand play), and takes the Cerulean Bell card from
  `ActionMask.forced_card` (0.3 us) instead of scanning the hand.
- **`won`.** `Game.won` is the raw `G.GAME.won`, set for the Ante 8 boss before the game-over test, so losing that boss
  sets it (verified: Ante 8 Hook lost with one hand -> `Game.won` True, `game_state(game).won` False). The wrapper uses
  `game_state(game).won` (`env_state`, 1.6 us). A test fixes it: lose the Ante 8 boss, `run/won` is False.
- **Types 21 and 22** (`RerollBoss`, `BuyAndUse`) are not in `shop_view`'s ten `SHOP_TYPES`; the core port masks them in
  `RunWrapper.action_masks` (listed difference 2) so the head never sees an all-zero row for a legal action. Spectral v1
  may unmask `BuyAndUse` with its own row.
- `IDLE_ACTION_TYPES` 15-20 keep their names and ids on 0.2.3 (verified: the 23-member `ActionType`).

## 5. Parity: what "one-to-one, proven" means when no seed plays the same game

Seeds deal different games on 0.2.3, so a panel replay cannot prove parity of *our* code. Parity is proven on **the same
state**: a Python state is transferred to Rust and both stacks are asked the same question.

**Part A, the state transfer.** A converter `py_state_to_snapshot(raw_state) -> dict` in the harness (not in `scripts/`):
the Python engine's `raw_state` fields map onto the snapshot schema (`docs/snapshot-schema.md`: `areas`, `blind`,
`game`, `hands`, `rng.streams` as stream key -> value, `round_resets`, `current_round`); both engines are ports of the
same Lua, so the names mostly match, and both RNGs are the Lua `pseudorandom` with per-key stream values, so the RNG
state transfers too. `Game.from_dict` validates it (sort ids unique and ascending, seeds consistent). The inputs are
**regenerated, not held**: `tests/fixtures/42404f6/*.npz` are golden observations, and the 2,357 and 2,353 walk states
exist only while the Python engine replays the walks (`tests/test_pure_score.py`, `tests/test_honest_view.py`). So the
harness runs in two venvs: `py-42404f6` replays the walks and exports each `raw_state` (and `pure_score`'s answers) as
JSON-safe records; `py-rust023` runs the converter, `Game.from_dict` and the port. The converter therefore maps JSON-safe
fields only, which fits the snapshot schema. Other inputs: the recorded shop C events and visits
(`data/jackdaw_42404f6/shop_baseline/*/`, which carry the offers and decisions but not the full state, so their states
are regenerated the same way from the recorded game seed), and the teacher01 decisions. For each transferred state: `pure_score` total vs `rust_score` total per combo (expected equal on
deterministic boards unless a rule fix applies: each difference is classified by hand as rule fix, listed difference or
bug, and a bug stops the stage); the honest menu arrays; the discard menu; the mask and the action table (same legal
state -> same 452-entry blocks); the shop view's rows; shop C's decision at the visit; the lookahead's choice. The
converter is the port's largest new piece of test code (a few hundred lines) and the thing that makes the owner's
"proven" possible; if a field cannot be mapped (a `sim` runtime field), the state is skipped and the count reported.

**Part B, matched boards built independently** (the 31 Oct E.3 method): the same jokers, hand and blind built with
`GameBuilder` on Rust and by injection on Python, scores compared; the fallback where the transfer cannot load a state,
and the check that the transfer itself is honest.

**Part C, in play.** `score/checks` vs `score/matches` on 300 non-panel games of a ported recipe (the engine's actual
score against the menu's prediction), mismatches only of the listed kinds; the dead-end and refusal counters at zero.

Expected non-parity, stated in advance so the reviewers can check it: the rule fixes (facts section 3) on the states
they touch (e.g. Blueprint/Brainstorm copies, Bootstraps, hand visibility, pack and shop counts); listed differences 2-6;
jackdaw's own encoder (`observation_buffer`) against the Python encoder for the same state, which is upstream's parity
claim, not ours, and is sampled (20 states) and reported, not gated.

## 6. Networks and the retrain chain (decision 4)

No trained network transfers: the logits are per table index, the table is version 2 (two new types, different
legality rules), and the observation values differ even at equal shapes. Fine-tuning a 42404f6 network on Rust would
measure a network acting in a changed action space, which the 31 Oct note and the facts both reject; the plan does not
offer it.

Option B's chain, with box-hour **forecasts** from the measured Python costs and the Stage 0/1 speed factors (to be
replaced by measurements as each stage lands):

| Step | Recipe | Python cost | Rust forecast |
|---|---|---|---|
| B1 | run07's recipe from scratch, 3 seeds x 5M (honest menu, 500 slots) | about 1.6 h per seed (859 steps/s, 8 envs) | 1.6-2x -> about 1 h per seed, **3 h** |
| B2 | teacher data: lookahead + C decisions on non-panel seeds (29,198 decisions) and the step-0 panel | step-0 panel 6.2 h (4 arms) | shop C 3-5x, lookahead 2x -> **2-3 h** |
| B3 | gapw01's recipe (BC + value gap) 3 seeds | about 1 h | **1 h** |
| B4 | ft01's recipe (PPO fine-tune, shop C in the loop, 1M), 3 seeds | 15-32 steps/s -> 9-18 h per seed | 3-5x on shop C -> about 3 h per seed, **9 h** |
| B5 | shop01b's recipe (DAgger, 3 rounds, 6,000 label games, BC) | about 6-8 h | **2-3 h** |
| B6 | shop02's recipe (head PPO 1M, trunk frozen), 3 seeds | 2.6 h per seed | 1.5x -> **5-6 h** |
| B7 | shop03's recipe (trunk unfrozen, 1M), 3 seeds | 2.8-3.5 h per seed | **6-8 h** |
| | panels for each (plain + arm A/C where the recipe had them) | 20-30 min per model-panel | **3-4 h** |
| | **Total** | | **about 30-40 h** (option A, the whole chain with the 5M and 2M rows: 80-120 h) |

Each step is its own pre-registration (campaign protocol), judged within 0.2.3 by the usual rules; its Python twin's
row is quoted beside it as "same recipe, Python engine, unpaired". The first Rust-trained recipe is B1, chosen because it
is the cheapest trained reference and the one most readouts (run endings, failure analysis) were built on.

## 7. Baselines, the version break and how the move is reported (coordinator items 3 and 5)

**Replayed exactly (Stage 5):** random, greedy, greedy-discard, lookahead (`baselines.py --out data/jackdaw_0.2.3/...`),
greedy + C and lookahead + C (`lookahead_shop_panel.py --record`). These are the new reference rows every Rust recipe is
judged against (the lookahead + C teacher at 13.09 +/- 0.49 on ca0c061 is the number the shop line has been chasing; its
Rust value is the first thing the move reports).

**The version break.** `reevaluate.jackdaw_commit()` and `golden.jackdaw_commit()` become `jackdaw_version()` =
`importlib.metadata.version("jackdaw")` ("0.2.3"); folders `data/jackdaw_0.2.3/` and `tests/fixtures/0.2.3/`;
`reevaluate.py` skips network rows whose recipe was trained on another version and lists them as "not replayable:
trained on 42404f6"; `data_dir()` follows the installed version; the nine scripts that read `data/jackdaw_<x>/` follow
`data_dir()` as the 42404f6 plan arranged. Old folders and fixtures stay untouched as the record.

**Reporting, modelled on entry 37 but honest about what differs.** Entry 37 could pair every game because 42404f6 dealt
the same games; 0.2.3 does not. The entry ("The simulator moves to Rust jackdaw 0.2.3") therefore reports:
1. *Why* (the owner's decision and reasons; the Python engine is unmaintained; 115 rule fixes; the Spectral M1-M5 among
   them), *what changed* (sections 1 and 4; the listed differences), *checks before the replay* (the parity tables of
   section 5 with their classified differences), *command*.
2. *The scripted players, old vs new*: one table, agent x (42404f6 mean +/- CI, 0.2.3 mean +/- CI, unpaired difference
   with its CI, wins before/after). Say plainly: **M1-M5 cannot be the cause of any move in these rows** (shop C never
   opens a Spectral pack); the candidates are the Red Deck rule fixes of facts section 3 and the table's sampler, and
   the entry names which fix each large per-row change is attributed to only when a transferred-state check shows it.
3. *Speed*: the Stage 1 and Stage 3 tables (random play, honest-menu env, shop C per visit, PPO steps/s) beside entry 37's.
4. *What it does and does not mean*: every recorded number stands on its version; comparisons stay within one version;
   from now on everything trains and is measured on 0.2.3; the recipes not rebuilt are named.
5. *Learn*: the two-cost lesson of section 0 (the per-board vs per-hand split), and "same shapes, different values".

**The results page.** `UPGRADES` is a list of version pairs rendered by `upgrade_table`, which pairs rows by agent and
mode across `jackdaw_<old>/` and `jackdaw_<new>/`. A third pair `("42404f6", "0.2.3")` would pair nothing (no network has
a row on both) except the scripted players, and would present unpaired means as if paired. The plan adds a new card
kind, "Engine move: jackdaw 0.2.3 (Rust)", with the table of item 2 (unpaired, both CIs), a note stating that no game
pairs across the move, and a link to the entry; the two existing upgrade cards stay. Shop recipes trained on Rust appear
in the own-shop card as today with the version in the row.

## 8. Install on both machines (facts section 4)

`requirements.txt` line 9 becomes two direct-URL requirements with environment markers (uv and pip accept both):
```
jackdaw @ https://github.com/TylerFlar/jackdaw-balatro/releases/download/v0.2.3/jackdaw-0.2.3-cp312-abi3-manylinux_2_28_x86_64.whl ; sys_platform == "linux"
jackdaw @ https://github.com/TylerFlar/jackdaw-balatro/releases/download/v0.2.3/jackdaw-0.2.3-cp312-abi3-macosx_11_0_arm64.whl ; sys_platform == "darwin"
```
with the sha256 of each wheel in the comment (the Linux one is `07d093d1...1025a8` per the facts; record the macOS one
when downloaded) and the line "never install `jackdaw` from PyPI: that name is an unrelated project". No Rust toolchain
on either machine. Stage 4 installs it into `py-rust023`-style scratch venvs on both machines and runs the suite; Stage 6
rebuilds `.balatro` on both. `tests/golden.py` and `reevaluate.py` read the version, not `vcs_info` (decision 7).
`sync_machines.sh` is unchanged (`runs/`, `logs/`, skills).

## 9. Spectral v1 needs (facts section 6) and Aura: follow-on, not the core

All four needs are met in our wrapper over `Game` views, which is the same rewrite the core port makes, so they cost
little later and nothing now: (1) a pack view from `Game.pack_cards` keys (the Rust encoder shows a Spectral pack's cards
as face-down playing cards, verified by the facts' probe); (2) a held-consumable row from `Game.consumables` keys; (3)
targeted actions for the five Spectrals that already have them, and **Aura's selectable target as a listed difference of
the core port** (section 1, item 3): `RunWrapper` or the env's enumeration adds one `UseConsumable(entity, card)` /
`PickPackCard(entity, card)` per editionless hand card when the consumable is `c_aura` (`factored_to_engine_action`
accepts explicit targets) and masks the rest; a test cites card.lua's Aura branch and plays each target on a clone; (4)
masking `c_ectoplasm` by key through the table's `FactoredAction` entries. The core port builds (3) for Aura because the
owner asked; (1), (2) and (4) are Spectral v1's. **Correction to `spectral_cards.md` section 3:** Aura is *not* one action
per legal hand card on either engine (verified tonight on 0.2.3; the facts verified 42404f6).

**Upstream Aura PR** (decision 6b), after the plan is frozen: make Aura's target selectable in the Rust env (mask +
enumeration via `consumable_target_info`, a regression test citing game.lua:575 and card.lua's Aura branch, the
`ACTION_VERSION` bump CONTRIBUTING requires for "a mask allows a move it didn't"), council-reviewed before filing. Until it
lands, our wrapper's version is the listed difference.

## 10. Upstream contributions (decision 6)

| Ask | Why | Size | When |
|---|---|---|---|
| (a) `preview_play(cards, rng=...)` with `independent(seed)`, `low`, `high` | true bounds for the honest menu; independent rolls per hand instead of per board | an enum on the RNG draw path in `jackdaw-core` plus a `jackdaw-py` argument | issue now, PR if upstream agrees |
| (b) Aura's target selectable in the env | the owner's rule; vanilla lets the player pick | mask + enumeration + test; `ACTION_VERSION` 3 | after the plan is frozen |
| (c) `GymEnv` options for `MAX_ACTIONS`, `CARD_COMBO_BUDGET`, forced-card filtering off | lets us use the Rust fast path (9x on random play) with our table | runtime parameters where compile-time constants are today; the packed observation dtype depends on `MAX_ACTIONS` | after the port |
| (d) a `set_area` setup op (hand, deck) | boards in microseconds instead of 1.5-3 ms | `debug.rs` `apply_setup_op`, in the spirit of `add` and `set` | after the port, if Stage 0 shows boards dominate |

Each is a reusable piece for the community (goal 3) and each is filed only with the owner's approval and a council review.

## 11. Cost and risks

**Agent time:** about 4-6 weeks for Stages 0-6 (the parity converter and shop C are the long poles), plus the
review rounds (two reviewers per stage, about half a day each). **Box time:** Stages 0-4 at most 2 cores; Stage 5 about
2-4 h; Stage 7 about 30-40 h (option B). shop03 runs meanwhile (decision 1a).

**Risks, with the mitigation in the plan:**
- *The Stage 0 spike fails on real sampling* (stream coverage incomplete, tallies off, boards dominate): then the route
  is the snapshot-per-hand path for the affected boards (slower, still faithful) and decision 6d moves up; the port
  continues, the speed forecast drops. The gate is written so that this is found before Stage 2 is built.
- *The state-transfer converter cannot load many states*: parity falls back to part B's matched boards (fewer states,
  built by hand); the reviewers judge whether the sample suffices.
- *An unclassified difference in parity*: a bug in the port or in an engine; the stage stops, `diagnosing-bugs`, an
  upstream report if the Rust engine is wrong. No stage passes with an unexplained difference (the 42404f6 plan's
  escalation rule, applied per stage).
- *Two reviewers disagree*: one reconciliation round, then the owner.
- *Speed below forecast*: the honest-menu recipes are already bounded at 1.6-2x; the shop-in-the-loop forecast rests on
  Stage 0's count. Nothing in the plan's "done" depends on a speed number; the move is for correctness and maintenance.
- *shop03's thread and the port collide*: separate venvs and worktrees; no `data/` writes by the port before Stage 5;
  the campaign log says who holds the box.
- *Upstream reshapes or declines the asks*: the port does not depend on any of them (decision 3's interim, decision 2's
  route, the Python-table path).
- *The `won` flag*: the headline metric; fixed by `game_state(game).won` and a test (section 4).

## 12. Checks of the facts

Verified against code or by running (what I checked and found right):
- `Game`'s public API on `dev` has no hand setter and no RNG control; `apply_setup` ops are `force_boss`, `action`,
  `add`, `set` (dollars, chips, hands_left, ante) (`debug.rs` lines 322-380); `preview_play` clones and runs a real
  `PlayHand` (`game.py:334-342`). Right.
- The fast path (`DirectAdapter`) runs the step in `_core.GymEnv`, `_inner` is None, the table is `RustActionTable`;
  `MAX_ACTIONS` 500 and `CARD_COMBO_BUDGET` 200 are Rust constants (`gym.rs:14,16`); the Python-table path keeps the
  module globals and the `_card_actions(..., required)` signature. Right; and the Python-table path *does* honour our
  patches (verified: `Discrete(640)`, 218 + 218 full blocks after the deal with the three patches applied), at
  6,900 steps/s random play with upstream's defaults (load about 3) and 3,950 with our table under a load spike of 19
  (contaminated; Stage 1 measures).
- 23 action types, ids 0-20 unchanged, 21 `RerollBoss`, 22 `BuyAndUse`; `ACTION_VERSION` 2. Right.
- The release wheel for Linux installs into a venv and `direct_url.json` has no `vcs_info`. Right (and decision 7 follows).
- Aura: `consumable_target_info` = `(0, 0, False)`, default target `[0]`, on 0.2.3. Right; `spectral_cards.md` section 3
  is wrong on this point.
- CHANGELOG: 0.2.1-0.2.3 play the same runs as 0.2.0; 0.2.3 is speed plus stricter snapshot import. Right.
- `debug_add` on a clone about 4-10 us; `GameBuilder` board 40-80 us; `to_dict` about 1.3-3.4 ms. Right (my 2-core
  numbers sit at the quiet end of the facts' loaded-box range: `preview_play` 16-35 us, `to_dict` 1.35 ms).

Corrections and additions:
1. **"The 31 Oct blocker has not moved" is right about the API and wrong about the consequence.** The ms cost is per
   *board*, not per hypothetical *hand*: emptying the hand once by snapshot and refilling it with `debug_add` on a clone
   costs about 35 us per hand with a preview (section 0). Shop C, the discard menu and the lookahead can run several
   times faster than today without an upstream change. The facts' conclusion 1 and section 2's last paragraph should
   say so.
2. **`_MASK_TABLE` is a blocker for the 640-slot table on the Python path**, not "not a blocker": the base env's
   `_output_mask()` calls its own `action_masks()`, which indexes a 501-row table (section 4). One-line fix.
3. **`Game.won` is set when the Ante 8 boss is lost** (verified); the facts do not mention it, and a wrapper that reads
   it as today would count a loss as a win. Use `game_state(game).won`.
4. **`Game.hand` costs about 185 us per read** (JSON view); the facts list the view as "cheap" by implication. It shapes
   the wrapper (one read per step) and the honest-menu speed forecast.
5. **Shop visit counts for the forecast**: the recorded run07_s1 + C panel has 3,360 visits in 300 games (11.2 per game)
   and 0.33 s of valuation per visit on 42404f6; the facts' 52,000-states figure is ft01's ca0c061 profile. Both are
   quoted; Stage 0 replaces them.
6. The facts' timing table was taken on a loaded box (they say so); the ratios hold, the microseconds are 1.5-2x high.

RECOMMENDATION: GO, as the owner decided, in eight stages with two-reviewer gates: (0) a half-day spike that confirms
the empty-hand board route on shop C's real sampling and settles the stream list, the tallies and the board count; (1) the
env layer on jackdaw's Python-table path with our 640/218/unfiltered table, one state read per step, `game_state().won`
and the `_MASK_TABLE` fix; (2) the scoring stack on `Board`/`Scorer` with the interim bounds (owner approval needed) and
the state-transfer parity harness; (3) shop C arms A and C, the lookahead, the shop view and heads, with transferred-state
parity; (4) version-named data and fixtures, the two wheel URLs, a new unpaired "engine move" card; (5) the six scripted
players replayed after shop03 closes; (6) the pin switch and merge once the port has passed, which is the move's "done";
(7) option B's chain retrained on `main`, each step pre-registered. shop03 runs on 42404f6 meanwhile. File the
`preview_play` RNG-modes issue now and the Aura PR after the freeze, both council-reviewed; Spectral v1's needs stay
follow-on.
