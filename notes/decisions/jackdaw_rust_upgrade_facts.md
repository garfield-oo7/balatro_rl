# jackdaw 42404f6 -> Rust 0.2.3: facts before a plan

Written 8 Nov 2026, about 23:00-23:30 SGT, by the jackdaw-rust-upgrade thread (worktree `jackdaw-rust-upgrade`, Opus 5.5).
The owner asked on 8 Nov about 23:30 SGT: "instead of creating separate bug fixes for our thing, why don't you just get our
version of jackdaw up to speed with the current development cycle." This note gathers the facts only. Nothing was built,
no pin changed, no experiment touched. The earlier decision this revisits: `advisor/rust_port_decision.md` (31 Oct, no-go
on 0.2.2). Raw outputs and the probe scripts of this pass: `notes/decisions/rust_upgrade_023/`.

Upstream as of `git fetch upstream` on 8 Nov: `main` = `cb8bb1b` (Release 0.2.3, 3 Nov); `dev` = `06b1ada` (0.2.3 plus
PR #44: the vector pool's idle spin and `RAYON_NUM_THREADS`; no engine or API change). Our pin: `42404f6`
(`requirements.txt:9`), upstream's last Python-engine commit, 23 Oct SGT.

**Owner decision, 8 Nov about 23:10 SGT (after these facts were gathered): GO.** "It is better to move to the Rust
development of jackdaw-balatro rather than sticking to the Python implementation, since upstream has already switched over
to Rust. We'll be better off porting all of our work from Python to Rust and working on that, rather than continuing on
Python, which is filled with bugs that have now been fixed in the Rust development cycle." (voice transcription, cleaned
up; relayed by the Spectral thread). Section 5's options are background now; the plan is a porting plan.

## 0. Summary in plain language

1. **The 31 Oct blocker has not moved.** 0.2.3 is a speed release. Its public `Game` API is the same as 0.2.2's: no call
   sets a hand, no call scores arbitrary cards and jokers, no call previews a play with a controlled RNG. The only way to
   build a "what if the hand were these cards" state is still export snapshot -> edit -> load, which costs milliseconds,
   against about 70 us for the Python engine's pickled copy. Shop C, the discard menu and the lookahead teacher build tens of
   thousands of such states per 1,024 training steps, so they would still run no faster on Rust (section 2).
2. **0.2.1, 0.2.2 and 0.2.3 play exactly the same runs as 0.2.0.** All the rule changes came in one step, 0.2.0 (115 fixes,
   new action table version 2, new sampler). A port to 0.2.3 is a port to 0.2.0's game plus speed (section 3).
3. **Every panel number and every trained network would have to be redone.** A seed deals a different game on Rust, so no
   old number pairs with a new one. The observation shapes are identical, but the action table changes (23 action types
   instead of 21, joker reordering, a free-move cap), so every network's per-index logits point at different actions
   (section 3).
4. **Our env wrapper would not work as it is.** On 0.2.x the standard env (`DirectAdapter`) runs the whole step inside Rust:
   our patches of jackdaw's Python action table and our `raw_state` reads do nothing there (verified, section 1.2). Keeping our
   640-action full table needs jackdaw's slower Python table path or a new upstream option.
5. **The Spectral fixes that prompted this matter little today.** shop02 opened 2 Spectral packs in 900 panel games
   (handoff.md). The fixes are real, but our agents almost never meet the cards.
6. **Install is easy on both machines**: official prebuilt wheels exist for Linux x86_64 and macOS arm64; no Rust compiler
   needed, as long as the pin points at the wheel rather than at git (section 4).

## 1. What changed upstream that our code uses

### 1.1 Engine imports (`jackdaw.engine.*`): all gone in 0.2.x

Rust 0.2.0 deleted the Python engine: "`jackdaw.engine` keeps only the action types (`jackdaw.engine.actions`) and the data
tables" (`CHANGELOG.md` [0.2.0], Breaking changes; `git ls-tree upstream/main jackdaw/engine/` = `__init__.py`, `actions.py`,
`data/*.json`). Every import below fails on 0.2.3. `grep -rnE "^\s*from jackdaw\.engine|import jackdaw\.engine" scripts tests`:

| Module we import | Our call sites | What it does for us | 0.2.3 replacement |
|---|---|---|---|
| `scoring.score_hand`, `ScoreResult` | `pure_score.py:63`; `tests/test_pure_score.py:26,188` | The frozen scorer every scored menu, shop C, the lookahead and the honest view use (entry 19) | None that takes arbitrary inputs. `Game.preview_play(cards)` scores a play on a copy of a real game, real RNG; `Game.scoring_cards` gives hand name and scoring positions only |
| `rng.PseudoRandom` | `pure_score.py:62`; `tests/test_pure_score.py:25` | The "copy" / "independent" RNG modes and the bounds stand-in RNG (`Scorer.bounds`) | None. RNG lives inside the snapshot (`docs/snapshot-schema.md`, `seed`, `hashed_seed`, `streams`); only reachable through the ms-scale snapshot route |
| `card` (module, `_sort_id_counter`), `card.Card` | `pure_score.py:61`; `deck_precheck.py:149`; `deck_value.py:55,65`; tests `test_pure_score.py:22`, `test_deck_precheck.py:79` | Build hypothetical cards; keep sort ids from colliding | `GameBuilder.card()` (adds to the hand; does not replace), `Game.debug_add("H_A", ...)`; snapshot edit. 0.2.3 now *rejects* snapshots whose sort ids collide or reach 2^24 (CHANGELOG 0.2.3 "Changed") |
| `card_factory.create_joker`, `create_consumable` | tests `test_scripted_shop.py:21`, `test_honest_view.py:17`, `test_hand_pool.py:22`, `test_pure_score.py:23,342`, `test_scored_menu.py:136,152` | Inject jokers into golden walks and fixtures | `Game.debug_add(key)` (about 4-8 us on a clone) or `GameBuilder.joker()` |
| `game._joker_end_of_round_effects`, `game._apply_consumable_result` | `pure_score.py:342`; `deck_precheck.py:89`; `deck_value.py:82` | Private engine functions: end-of-round joker value, apply a Tarot to a hypothetical deck | None (private Rust). Only by stepping a cloned `Game` |
| `consumables` (module) | `deck_precheck.py:88`; `deck_value.py:81` | Tarot effects on hypothetical decks | None; step a clone |
| `hand_eval.evaluate_hand` | `baselines.py:220`; `proto_discard_feature.py:38,71` | Poker-hand detection on arbitrary cards (lookahead, discard prototype) | `Game.scoring_cards(positions)` on a real hand only; arbitrary cards need our own evaluator |
| `blind.Blind` | `scripted_shop.py:140,158`; tests `test_pure_score.py:21`, `test_honest_view.py:127` | Blind chip targets, boss effects for hypothetical boards | `Game.blind` view (read-only); `GameBuilder.boss(key)` |
| `economy.spendable_dollars`, `can_afford` | `scripted_shop.py:457,505`; `shop_view.py:77`; `tests/test_scripted_shop.py:116` | Shop money rules | None exported; re-implement (small) |
| `hand_levels.HandLevels` | `tests/test_pure_score.py:24` | Planet levels in hypothetical scoring | `Game.hand_levels` (read-only mapping) |
| `packs.generate_pack_cards` | `deck_precheck.py:150` | Hypothetical pack contents | None |
| `data.prototypes` (JOKERS, TAROTS, BOOSTERS), `data.enums` (Rank, Suit), `data.hands` (HandType, HAND_BASE) | `shop_analysis.py:23`; `deck_value.py:46,205`; `scripted_shop.py:638`; `discard_menu.py:38,39`; `proto_discard_feature.py:37` | Static tables | The JSON stays (`jackdaw/engine/data/*.json`, loader `jackdaw.engine.data.load`); the Python classes and constants are gone, so each use is a small rewrite |

### 1.2 The Gym env and its internals

Verified by running `rust_upgrade_023/fastpath.py` in a 0.2.3 venv (game seed 987654, not a panel or pilot seed):

```
_inner None _core GymEnv table RustActionTable info keys ['action_mask']
step info keys ['action_mask']
```

- `BalatroGymnasiumEnv(adapter_factory=DirectAdapter)` (what `balatro_wrappers.make_base_env` builds,
  `balatro_wrappers.py:140-141`) runs every step in `jackdaw._core.GymEnv` (0.2.3 `gymnasium_wrapper.py:258-273`). `env._inner` is
  `None` and `env._action_table` is a Rust-backed `RustActionTable`.
- Consequences for our wrapper (`balatro_wrappers.py`):
  - `RunWrapper.raw_state` reads `self.env._inner._adapter.raw_state` (line 182): fails (`_inner` is `None`). 0.2.x has no state
    dict at all ("`info["raw_state"]` is now `info["game"]`, a live `jackdaw.core.Game`", CHANGELOG 0.2.0). **41 files** read
    `raw_state` (136 lines; `grep -rlE raw_state scripts tests`), each a rewrite to `Game` views, not a rename.
  - The patches of `_jw._card_combos`, `_jw.FactoredAction`, `_jw._card_actions`, `_jw.CARD_COMBO_BUDGET` and `_jw.MAX_ACTIONS`
    (lines 70-131) change only jackdaw's Python table. The Rust table has compile-time constants `MAX_ACTIONS = 500` and
    `CARD_COMBO_BUDGET = 200` (`crates/jackdaw-env/src/gym.rs:14,16`) and always filters by Cerulean Bell's forced card
    (`gym.rs:393,415`). So on the fast path: no 640-action space (run10 onward), no 218-combo full table (`set_combo_budget`),
    no unfiltered Cerulean Bell table (`jackdaw_upgrade_facts.md` section 3).
  - The Python table path still exists for any adapter that is not a `DirectAdapter` (`gymnasium_wrapper.py:274` ->
    `BalatroEnvironment`), with the same globals and `_card_combos(legal, first, stop, required)` signature as 42404f6
    (`gymnasium_wrapper.py:107-170`, `512-570`). Using it keeps our tables but gives up the Rust step. Its speed was not
    measured. Note: `_MASK_TABLE` is sized from `MAX_ACTIONS` at import (line 61); our wrapper overrides `action_masks()`
    (`balatro_wrappers.py:206`), so that is not a blocker.
- Still present with compatible names: `ActionType` (now 23 members), `DirectAdapter`, `get_consumable_target_info`
  (`action_space.py:172`, now takes a `Game`), `observation.center_key_id`, `NUM_CENTER_KEYS`, `encode_observation` (now
  takes a `Game`), `_subsample` (3 arguments, xoshiro RNG instead of numpy), `_build_obs`, `_enumerate_actions`.
- Gone: `observation._compute_hand_analysis`, `encode_global_context`, `encode_playing_cards_batch` (used by
  `honest_view.py:68`, run07 onward), `encode_joker`, `encode_consumable`, `encode_playing_card`, `encode_shop_item` (used by
  `shop_view.py:78`, every shop-head recipe). The encoder is Rust (`crates/jackdaw-env/src/observation.rs`); Python gets
  only the whole observation (`Game.observation_buffer`).
- `ACTION_VERSION = 2` (`action_space.py:111`, from `_core`); our code never reads it (`grep ACTION_VERSION scripts tests`: none).

### 1.3 Shapes (verified, `rust_upgrade_023/layout.py`)

```
0.1.0 (42404f6) {'consumable': (2, 7), 'entity_counts': (5,), 'global': (235,), 'hand_card': (8, 15), 'joker': (5, 15),
                 'pack_card': (5, 15), 'shop_item': (10, 9)} Discrete(500)   21 action types
0.2.3           same shapes, Discrete(500)                                      23 action types (+ RerollBoss, BuyAndUse)
```

The global feature layout docstring (`observation.py` on `dev`, [0:235]) has the same slots as 42404f6's. Same width does
not mean same values: rules, sampler and encoder implementation differ, and the action indices differ.

### 1.4 Size of the port

Modules that hold engine logic or read game state, with line counts: `scripted_shop.py` 1,204 (shop C, bit-identity
tested), `pure_score.py` 355, `hand_features.py` 326, `baselines.py` 313 (lookahead teacher), `balatro_wrappers.py` 308,
`deck_precheck.py` 297, `deck_value.py` 221, `shop_view.py` 162, `honest_view.py` 160, `discard_menu.py` 113,
`hand_pool.py` 112; plus `failure_analysis.py`, `board_matched.py`, `shop_head.py`, `slot_head.py`, `run_endings.py` and the
diagnostics. 59 of the files under `scripts/` and `tests/` mention jackdaw; 25 of the 39 test files do.

## 2. Has the 31 Oct blocker moved? No

**From the code (the evidence that decides it):**
- `jackdaw/core/game.py` public methods on `dev` (lines 84-344): `new`, `from_dict`, `to_dict`, `replace_state`,
  `scoring_cards`, `step`, `legal_actions`, `bot_view`, `bot_request`, `apply_setup`, `debug_add`, `debug_set`,
  `debug_restock_shop`, `clone`, `freeze`, `state_hash`, `observation_buffer`, read-only views, `record_scoring`, `last_play`,
  `check`, `preview_play`. `git diff a9604a6 upstream/dev -- jackdaw/core` is empty: the Python API is unchanged since 0.2.2.
- `debug_set` still writes only money, chips, ante, round, hands, discards (`game.py` docstring; `debug.rs` `"set"` arm
  lines 363-376 on `dev`: dollars, chips, hands_left, ante). No hand, deck order or RNG setter.
- `preview_play` still clones and runs a real `PlayHand` with the copy's real RNG (`game.py:334-342`).
- 0.2.3 made snapshot import stricter, not cheaper: it now checks sort ids (CHANGELOG 0.2.3; PR #42).
- The 31 Oct advisor's proposal to ask upstream for a hand setter and RNG-controlled previews was **never filed**:
  `gh issue list -R TylerFlar/jackdaw-balatro --state all` lists issues #13-#31 only, none about it. Waiting for upstream
  is therefore waiting for something nobody has asked for. The owner is an upstream contributor (PRs #26-#30, #39-#41, #45 as
  garfield-oo7), so contributing the API is also possible.

**Measured (corroborates; ratios only).** Same board as 31 Oct (`rust_speed_bench/board.py`, game seed "BENCH1"), 0.2.2 and
0.2.3 official wheels, `rust_upgrade_023/ab.py`, one core (CPU 4), two alternating rounds, 22:54 SGT.
**Caveat: the box was loaded** (load average 7-8; five processes of another project at 100%), and the first runs had two
benchmarks on SMT siblings (CPUs 2 and 3). Absolute times came out about 1.5-2x the 31 Oct ones and one 0.2.2 "swap hand"
repeat swung from 7.5 to 4.0 ms. Read the ratios, not the microseconds. Stopped there: with five foreign workers on the box,
the 6-worker cap left one core.

| Operation (best of 5, us) | 0.2.2 r1 | 0.2.3 r1 | 0.2.2 r2 | 0.2.3 r2 | 31 Oct 0.2.2 (quiet box) |
|---|---|---|---|---|---|
| `preview_play` flush (5 jokers) | 69.5 | 57.0 | 68.8 | 50.4 | 26.6 |
| `clone` | 3.47 | 3.82 | 3.48 | 3.48 | 1.55 |
| `to_dict` | 3,304 | 3,444 | 3,318 | 3,129 | 1,506 |
| `clone` + `replace_state` | 4,097 | 4,112 | 4,079 | 3,764 | 1,822 |
| swap hand (to_dict, edit, clone, replace_state) | 7,526 | 7,625 | 4,021 | 6,957 | 3,455 |
| new board (`GameBuilder`, 5 jokers) | 79 | 71 | 40 | 66 | 32 |

- 0.2.3 / 0.2.2: `preview_play` about 0.75-0.85 (the 1.8x "Rust env" gain of 0.2.3 is in the env and table, not in a single
  preview); snapshot routes about 1.0. Scores identical (flush 1,955, Bloodstone board 3,081; `micro_rs023_wheel_1.json`).
- The Python 42404f6 side (pickled copy about 72 us, scoring about 310 us) is the 31 Oct figure
  (`rust_speed_bench/outputs/micro_py_42404f6_1.json`), **not re-measured**: `bench_py.py:35` resets on game seed 100,000, a
  panel seed, and `count_states.py:11` / `count_lookahead.py:54` default to it too. Anyone rerunning those scripts must change the
  seed first.
- So the 31 Oct arithmetic stands: a hypothetical state costs about 1.8 ms on Rust's public route (quiet box) against about
  70 us on the Python engine; shop C at about 52,000 states per 1,024 steps is still no faster on Rust. The cheap routes the
  31 Oct advisor listed (a fresh `GameBuilder` board per sampled hand, about 32 us quiet; `debug_add` on a clone, about 4 us)
  are still the only fast ones, with the same caveats (standard deck only, `card()` adds rather than replaces, uncontrolled
  RNG). The half-day spike that was to test them was never run.

## 3. Behaviour changes, and what they mean for comparisons

- **One step of change, then none.** 0.2.0: "many of its rules changed ... so a seed doesn't play the same run as in 0.1".
  0.2.1 (docs), 0.2.2 (scoring record) and 0.2.3 (speed) each say "The engine plays the same runs as" the previous release
  (CHANGELOG). PR #44 on `dev` changes threading only.
- **Rules fixed in 0.2.0** (CHANGELOG "Rules", 115 in total), the ones our Red Deck, White Stake games can meet: Blind
  `disable` in full (Chicot, Luchador), The Ox, Amber Acorn, Crimson Heart, The Manacle, the boss reset at defeat, debuff checks
  after cards change; jokers Blueprint/Brainstorm, Satellite, Bull, Bootstraps, Mime, Hologram, 8 Ball, Hallucination,
  Ceremonial Dagger, Madness, Riff-raff, Mr. Bones, Joker Stencil; editions and costs, Ectoplasm, Ankh, copies, sticker
  eligibility, playing-card prices, hand visibility, card order in deck and hand, `SortHand`; Orbital/Boss/Coupon/pack tags,
  Overstock, the shop's purchase counts, Negative cards at full slots; RNG details (LuaJIT NaN handling, float formatting,
  poker-hand visit order). Decks other than Red, challenges and stakes above White do not touch us.
- **The five Spectral fixes** (M1 Ectoplasm's growing cost, M2 Ankh at full slots, M3 Ankh's Negative copy, M4 debuffed
  targets, M5 Hologram with Spectral-made cards) are in 0.2.0 onward (`notes/upstream/jackdaw_spectral_fixes.md` section 2).
  How often they bite today: shop02 opened **2 Spectral packs in 900 panel games** against 1,480 Buffoon packs (handoff.md,
  "Unusual on the box"). The spectral note calls M1-M5 loophole candidates *if* an agent learns to use Spectrals.
- **Face-down observation (#25 / PR #30).** Already in 42404f6 (merged before the Rust port; `jackdaw_upgrade_facts.md`
  section 4). The Rust encoder keeps the same behaviour (`observation.py` docstring on `dev`: "A face-down card encodes only
  face down and its position"; [232] "face-up debuffed hand cards / hand size"). Not a new difference, but our
  `honest_view.hide_in_base_obs` rebuilds those slots with Python encoder functions that 0.2.x no longer has.
- **Action table version 2**: `RerollBoss` (21) and `BuyAndUse` (22); jokers reorderable at every decision point; at most 10
  free moves (swaps and sorts) in a row (`max_free_moves`); refused actions truncate the episode (`on_refusal="truncate"`)
  instead of raising; the table's sampler is xoshiro256** instead of numpy. Our stall mask (`IDLE_ACTION_TYPES` 15-20,
  `balatro_wrappers.py:60`) already hides swaps and sorts; the free-move cap and refusal truncation would show up in our
  dead-end and truncation counters and need checking.
- **For comparisons:**
  - Across versions: no pairing. Panel seed 100,000 deals a different game on 0.2.3, so no `data/jackdaw_42404f6/` row can
    be compared seed for seed with a 0.2.3 row. The paired 300-seed design still works *within* 0.2.3 for new-vs-new rows.
  - Every agent and baseline the project still compares against would need a 0.2.3 panel: random, greedy, the lookahead
    (+A, +C), run07 + C (the 11 wins in 3,600 games), ft01, shop01b/c, shop02, shop03 when it exists.
  - Networks: input shapes match, so a 42404f6 network *loads*; but its action logits are per table index, and the indices
    move (two new types, reorder actions, different rules about what is legal). Its panel number on 0.2.3 measures a network
    acting in a different action space. Re-evaluation alone is not a fair test of a recipe; retraining (or at least
    fine-tuning) is. The shop head scores each row from what it does (`shop_head.py` docstring), so it is less tied to
    indices than the base logits, but it still depends on `shop_view.py`, which uses the removed encoder functions.
  - Earlier version breaks the tooling already handles: `data/jackdaw_<commit>/`, `tests/fixtures/<commit>/`,
    `reevaluate.py`, `build_results_page.py`'s `UPGRADE` constant (`jackdaw_upgrade_facts.md` section 6). A Rust break is
    larger: `golden.jackdaw_commit` reads `direct_url.json` from a VCS install, which a wheel install does not write.

## 4. Cost and risk

- **What must be rewritten**: the whole hypothetical-scoring stack (`pure_score`, its RNG modes and bounds), shop C,
  the discard menu, the lookahead teacher, hand features, the honest view, the shop view, deck value / precheck, the run
  wrapper's state reads and action-table control, failure analysis and board matching. The 31 Oct estimate was "a multi-week
  agent campaign with a parity harness of its own, during which no experiment runs on the box"; nothing found today makes it
  smaller, because the hard part (fast, RNG-controlled hypothetical states) is still missing upstream.
- **What guards it today**: 39 test files (25 touch jackdaw), golden fixtures under `tests/fixtures/<commit>/`, the shop C
  bit-identity tests, `BALATRO_SCORE_GUARD=1`. Most of them assert behaviour of the Python engine (bit-identical fixtures),
  so on Rust they would be replaced, not reused.
- **Running campaigns**: nothing of shop03 runs now (its plan waits on owner round 4, `shop01_campaign.tsv` last row
  14:26 UTC 8 Nov). shop03 trains from shop02's zips on 42404f6. A port would either wait for shop03 to finish or restart
  it on 0.2.3 from a retrained base; mixing engines inside one campaign breaks its comparisons.
- **The two machines**: the v0.2.3 GitHub release has `jackdaw-0.2.3-cp312-abi3-manylinux_2_28_x86_64.whl` (sha256
  `07d093d1...1025a8`, installed cleanly into a scratch venv with `uv pip install`, glibc 2.43 here) and
  `jackdaw-0.2.3-cp312-abi3-macosx_11_0_arm64.whl` (`gh release view v0.2.3 -R TylerFlar/jackdaw-balatro`). No Rust compiler
  is needed on either machine **if** `requirements.txt` points at the release wheel URL; a `git+https` pin (today's form)
  builds from source and needs Rust 1.98.1 and maturin (`rust-toolchain.toml`; no `cargo` on the Linux box). Never install
  `jackdaw` from PyPI: that name is an unrelated project.
- **Speed for the recipes that matter now**: shop03 and the shop-head recipes train with shop C absent from the loop (own
  shop) but with the scored menus and the discard menu, which use `pure_score`'s hypothetical states. Their profile on
  42404f6 has not been split the way ft01's was; on 31 Oct the plain run07 recipe was modelled at about 1.6x on Rust (ceiling
  2x while SB3's subprocess loop stays). 0.2.3's env speedup (1.25x for `BalatroGymnasiumEnv`, CHANGELOG) moves the engine
  share, not SB3's.

## 5. Options (facts for the advisor; no recommendation here)

| Option | Cost | Gain | Risk |
|---|---|---|---|
| (a) Full port to 0.2.3 now | Multi-week rewrite (section 4); every panel and baseline re-measured; every network retrained; shop03 paused or restarted | All 115 rule fixes and future upstream fixes; Rust env speed for the plain parts | Hypothetical states slower than today until a cheap API exists; two engines' bugs during the move; the project's experiment line stops for weeks |
| (b) Staged port: first a parity / evaluation harness on 0.2.3 (one recipe end to end, e.g. run07 + its menus, panel on both engines, read the differences), then decide | Weeks to a working harness, less than (a); no change to the running line | Measures what the rule changes do to our agents and what the speed really is, before committing | The harness itself needs the hypothetical-scoring rewrite to run any scored-menu recipe; risk of building half of (a) anyway |
| (c) Stay on 42404f6, carry the Spectral fixes (M1-M5) as patches in the owner's fork, pin the fork | A few days per fix (Python engine code we already read in the spectral note) plus re-recording fixtures; panel rows change only where Spectrals occur | Fixes the known loophole candidates without a rewrite; experiments continue | The fork drifts; only the fixes we choose; the other 110 Rust fixes stay missing; engine bugs remain ours |
| (d) Wait for an upstream API change (hand setter, RNG-controlled preview, arbitrary scoring) | Nothing now | Port later when it pays (31 Oct condition 1) | Nothing has been asked for (section 2); waiting alone changes nothing |
| (e) Contribute the API upstream (owner as garfield-oo7), then port | Rust work in jackdaw-core and jackdaw-py; review time upstream | Removes the blocker for us and for other users (goal 3); fits upstream's own `preview_play` / `debug_add` design | Upstream may decline or reshape it; we cannot file without the owner's approval |

The 31 Oct "go" conditions, checked today: (1) cheap hand setter / RNG control: **no**; (2) shop C out of the training loop:
**partly** (shop02/shop03 learn their own shop; the + C rows and the lookahead teacher still use it); (3) a Rust-only rule fix
matters for Red Deck wins: **not shown** (Spectral use is 2 packs in 900 games; the other fixes' effect on our panel is
unmeasured); (4) a natural reset point (Blue Deck at 50% twice): **not reached**.

## 6. Spectral v1 needs on the Rust env (input from the Spectral thread, 8 Nov)

The owner answered the Spectral round (`notes/research/spectral_questions.md`, commit `f815768`): **move to Rust first, as
its own piece of work, with every baseline replayed; Spectral work starts after the move.** That settles the
direction between options (a)-(e) above in favour of a move. Spectral v1 (later, on Rust) needs four things from the env.
How 0.2.3 exposes each, from probes `rust_upgrade_023/spectral_probe{,2,3}.py` (game seed "SPECPROBE1", not a panel or
pilot seed):

| Need | 0.2.3 today | Evidence | What we would add |
|---|---|---|---|
| Pack-card identity | **Hidden in the observation.** `pack_card` rows use the playing-card encoder (`D_PLAYING_CARD` 15; `observation.rs:370-372` `encode_playing_cards(areas.pack_cards())`). A Spectral pack's cards come out as zeros with only feature 7 (face down) = 1 and the position: `[0 0 0 0 0 0 0 1 0 0 0 0 0 0 0]`, `[... 1 ... 0.05 ...]` for Talisman and Hex. **Readable from `Game`:** `game.pack_cards` gives `CardView.key` (`c_talisman`, `c_hex`), `face_down=False` | `spectral_probe.py` output | Our own pack view in the wrapper (as `shop_actions` does on 42404f6), built from `Game.pack_cards` keys + `center_key_id`. No upstream change needed. An upstream encoder that gives non-playing pack cards a consumable/joker row would be a proposal |
| Held-consumable observation | Same 7-number row as 42404f6: center id as one scaled float, set /9, sell value, usable now, needs targets, max/min targets (`observation.rs:1095-1109`). Talisman `[0.204 0.556 1.585 1 1 0.2 0]`, Aura `[0.06 0.556 1.585 1 0 0 0]` | `spectral_probe.py` | Our own row from `Game.consumables` (`CardView.key` -> key embedding, as `shop_head` does for jokers). No upstream change needed |
| Targeted `PickPackCard` / `UseConsumable`, one action per hand card | **Exists for 5 Spectrals:** Cryptid, Deja Vu, Medium, Talisman, Trance report `(1, 1, True)`, and the Rust Gym table expands them to one action per legal hand card (`gym.rs:448-456`, `Targets::EntityCards` -> `card_actions(t, Some(e), lo, hi)`). Every other Spectral is one action, **Aura included**: `get_consumable_target_info` gives `(0, 0, False)` because Aura's config has no `max_highlighted`, so the engine applies a default target (lowest-index editionless hand card; `legal.rs:239`, `action.rs:259`). `Game.legal_actions()` lists each with its default targets | `spectral_probe2.py`, `spectral_probe3.py` (all 18 Spectral keys) | Aura's target choice is missing on **both** engines: 42404f6's `get_consumable_target_info` also returns `(0, 0, False)` without `max_highlighted` and uses `_default_use_targets` ("c_aura included", `action_space.py:640-643` in the 42404f6 venv). **This contradicts `notes/research/spectral_cards.md` section 3** (line 201: "the four seals, Aura, Cryptid ... one action per legal hand card"). To let the network pick Aura's target: our wrapper adds one action per editionless hand card (`card_target` set explicitly; `factored_to_engine_action` accepts explicit targets), or an upstream change to `consumable_target_info` (would change the action table, so `ACTION_VERSION` 3 under CONTRIBUTING's rule) |
| Mask one consumable key (Ectoplasm) | Not an env option. Possible in our wrapper: each table entry is a `FactoredAction` (`RustActionTable` is indexable: `t[0]` -> `FactoredAction(action_type=2, ...)`), and `game.consumables[e].key` / `game.pack_cards[e].key` names the card behind `entity_target`, so the wrapper can clear the mask bit of `UseConsumable` / `PickPackCard` / `BuyAndUse` entries pointing at `c_ectoplasm` | `spectral_probe2.py` | Wrapper code (`RunWrapper.action_masks`). An all-masked pack state needs `SkipPack` to stay legal (it is: `legal` in `spectral_probe.py` lists `SkipPack()`) |

Two facts for the move itself: (1) all four needs can be met in our wrapper over `Game` views, without upstream changes,
so they do not block the core move; (2) they argue for a wrapper that reads `Game` directly (keys, views) rather than
jackdaw's observation arrays, which is the same rewrite section 1.2 already requires for `raw_state`.
