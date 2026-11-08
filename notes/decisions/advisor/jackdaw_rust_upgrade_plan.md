# Advisor plan v2: the move from jackdaw 42404f6 (Python engine) to Rust jackdaw 0.2.3

**v2, 9 Nov 2026, about 00:10-00:50 SGT**, by the same fresh Claude Fable advisor (Fable 5.1) after council round 1
(`advisor/council_r1_sol.md`: OBJECT, 11 objections; `advisor/council_r1_opus.md`: AGREE WITH CHANGES, 7 objections) and
the coordinator's decisions for v2. v1 is commit `1e35014`. The response to every objection is in section 13. Inputs as
v1 (the facts, the 31 Oct no-go, the 42404f6 plan, the handoff, shop03's plan, the Spectral answers, entry 37, the project
code, `upstream/dev` read only) plus the two council notes, the coordinator's probes (`rust_upgrade_023/verify_r1.py`:
exact bounds low 13 / high 318 / live 78 on VERR1A; `deal_py.py` / `deal_rs.py`: 8 of 8 first-deal cards equal on
VERDEAL1 and VERDEAL2) and four more minutes of my own probes on two cores (`taskset -c 6,7`, game seeds `ADV*`, load
0.5-3). Nothing written but this file.

**Rules in force (owner, 8 Nov).** The port is **one-to-one**: every existing behaviour, script, CLI and test has a Rust
equivalent that gives the same answer on the same state, proven by parity checks, with exactly two kinds of allowed
difference: the **listed Rust rule fixes** (0.2.0's engine corrections, each named where it shows) and the **Aura target
improvement**. Every stage is reviewed in parallel by GPT-6.1-Sol and Claude Opus 5.5 and passes only when both agree, up
to **three rounds**, then the owner decides what is still open; council agreement is the owner's approval for process
steps. `main` switches to Rust only after the full port has passed. Experiments (training, panels) keep their own
pre-registration and owner process. shop03 runs on 42404f6 meanwhile (already approved).

## Decision needed (owner)

1. **Retrain scope on Rust.** All recipe code is ported either way. (A) rebuild every historical trained recipe
   (run07, run08, run09, run10, teacher01, slot01, gapw01, ft01, shop01, shop01b, shop01c, shop02, shop03 with their
   extensions), about 80-120 box-hours; (B) rebuild the shortest chain to today's recipe first (run07 from scratch,
   teacher data, gapw01's clone, ft01's fine-tune, shop01b's head, shop02, shop03), about 30-40 box-hours, the rest as a
   recorded backlog. **Recommend (B) first, backlog kept.**
2. **New upstream filings beyond the already-authorised Aura PR.** Candidates: (a) an issue for `preview_play` RNG modes
   (with exact bounds by board edit it is no longer needed for the port; a community nice-to-have); (b) later, a
   `set_area` setup op (hand and deck setter) and runtime `GymEnv` table options, which would make the exact per-hand route
   microseconds and reopen the Rust fast path. File now / later / not. **Recommend: none now; (b) after the port, with
   the measurements, as its own authorisation.**

### Reasons

1. The logits are per table index and the table is version 2; no network transfers. (B) gives the trained-from-scratch
   reference and the current line's recipe with one pre-registration per step; the owner's "every baseline" is then:
   scripted players replayed exactly, (B)'s recipes retrained, the rest a dated backlog, not a redefinition. Section 7.
2. Exact bounds and exact independent RNG are both reachable through snapshot edits (section 3), so no filing is a
   prerequisite. The `set_area` op would remove the 2.5 ms per-hand load on random and Hiker-touched boards. Section 11.

## 0. What is settled and what changed since v1

Settled by the owner or the coordinator: full scope, no cuts (v1's decision 5 is gone); version names
`data/jackdaw_0.2.3/`, `tests/fixtures/0.2.3/`; shop03 on 42404f6 meanwhile; Aura selectable; the council process.

Changed by the council's evidence (all verified by the coordinator or by me):
- **Exact bounds exist on 0.2.3.** Editing the board's `game.probabilities_normal` (1e9 for "high", 1e-9 for "low") and
  the range fields (`ability.extra.min`/`max` of Misprint) reproduces `Scorer.bounds`: low 13, high 318, live 78 on
  VERR1A (Bloodstone + Misprint). The bounds interim, `menu_random` and v1's listed difference 4 are gone.
- **Exact independent RNG exists on 0.2.3.** A board whose `run.seed = rng.seed = "NOPEEK<n>"`, `hashed_seed =
  pseudohash("NOPEEK<n>")` and `streams = {}` rolls what Python's `PseudoRandom("NOPEEK<n>")` rolls (Misprint 5 and 12
  on two seeds, Opus's probe). Shop C's `set_rng_mode("independent", seed_base)` schedule (hand k gets
  `NOPEEK{seed_base+k}`, every candidate board shares the hand's sequence) is reproduced exactly; v1's listed difference 6
  and the stream list are gone.
- **A seed deals the same opening on both engines** (8 of 8 first-deal cards on two seeds; Opus: same Ante 1 boss, deal and
  first shop on four seeds). Both engines are LuaJIT-exact ports; games stay identical until a rule fix or a changed RNG
  consumption. So **games pair by seed** until their divergence, and the parity design gains trajectory parity. Every "no
  game pairs across the move" of v1 is replaced.
- **`debug_add` does not carry per-card state** (`perma_bonus` and the other `ability` fields; Sol: 215 vs 15), and in the
  shop it puts cards in the deck, not the hand; `replace_state` refuses a phase change; `Game.from_dict` loads an edited
  snapshot into any phase (2.5 ms). So boards are built with `from_dict`, and the cheap `debug_add` refill is an
  optimisation allowed only where proven exact (section 3).
- Boss restrictions: Python's `score_hand` runs the blind's hand-debuff check itself (verified in `py-42404f6` on
  ADVPY: a one-card play under The Psychic scores **0**, a repeated hand type under The Eye **0**, a non-`only_hand`
  play under The Mouth **0**), and Rust's live preview gives the same 0, so those three need **no** board edit. Two
  effects do: Python scored a Cerulean Bell combo without the forced card (16) where Rust refuses, so the board clears
  `ability.forced_selection` (Rust then scores 16); and The Hook's two forced discards happen at press-play, outside
  `score_hand`, so the board disables The Hook. `current_round.hands_left` edits reproduce the legacy view's unadjusted
  count (Acrobat: 16 at 4 hands, 48 at 1) (probes ADVBOSS1 / ADVBELL1 / ADVACRO1 on 0.2.3, ADVPY on 42404f6). These
  are the scoring compatibility layer's tools.

## 1. Scope: everything moves; the listed differences

**Inventory.** Every module below gets a Rust equivalent, a parity gate and a review row; nothing is dropped. Sizes from
`wc -l`. "Gate" names the parity part (section 5) that proves it.

| Module (lines) | Rust route | Gate |
|---|---|---|
| `balatro_wrappers.py` (308) | composition adapter on jackdaw's Python-table path; `Game` reads; `_MASK_TABLE`; `game_state().won`; types 21/22 removed before subsampling; Aura expansion | A (masks, tables, rewards, terminals), T (trajectory) |
| `pure_score.py` (355) -> `rust_score.py` | `Board` (from_dict-built, NOPEEK-seeded), `Scorer` (per-hand board or proven refill), `bounds` by board edit, `BoardSequence` by real play on the board (section 3), `score_guard` by `state_hash` | A (per-combo totals and bounds bit-equal) |
| `hand_features.py` (326) both passes, `honest_view.py` (160), `discard_menu.py` (113) | legacy pass = copy mode (preview on a clone of the live game, `hands_left + 1` board); honest pass = exact bounds with the engine's pre-score state; face-down cards by a visible-only board whose derived fields are scattered back to the original rows | A (every observation key, shape, dtype, value), T |
| `shop_view.py` (162), `shop_head.py` (183), `slot_head.py` (126) | rows from `Game` views + `center_key_id`; the encoder sub-rows (`encode_shop_item`, `encode_joker`, `encode_consumable`, `encode_playing_card`) **rebuilt from `observation_buffer()` of the live game**, never dropped | A (rows bit-equal), T |
| `scripted_shop.py` (1,204) all arms A, B, C, D, C2, C2s, D2, C3, `hand_pool.py` (112), `record_shop_labels.py` (175), `shop_in_loop.py` (128) | `Valuation` stages 1 and 2 over `Board`; `_passives` applied to the board's `game` fields; `spendable_dollars`, `can_afford` reimplemented from the data tables | A (per-candidate `best` arrays bit-equal, decisions, events), T |
| `deck_value.py` (221), `deck_precheck.py` (297) (C3) | Tarot effects by `UseConsumable` on a board clone (`debug_add` consumable + step); pack contents by opening the pack on a clone | A |
| `baselines.py` (313), `train_bc.py` (445), `lookahead_shop_panel.py` (265), `diagnose_hand_play.py` (208) | lookahead over `Scorer` with its own board policy; `evaluate_hand(played).scoring_cards` by our own evaluator over `CardView`s (not `Game.scoring_cards`, which includes Stone and Splash) | A (options and labels bit-equal), T |
| `train_ppo_baseline.py` (407), `evaluate.py` (135), `reevaluate.py` (243), `sim_smoke.py` | env factory; versioned paths and manifests (section 8) | suite, T |
| `failure_analysis.py` (482), `board_matched.py` (248), `run_endings.py` (78), `shop_log.py` (88), `shop_analysis.py` (121), `shop_sample_size.py` (160), `diagnose_shop.py` (114), `facedown_play.py`, `bounds_field_check.py`, `nopeek_check.py`, `proto_discard_feature.py` (187), `export_tb_curves.py` | ported with the same CLI; each run once on a non-panel input in both engines and compared | A (outputs equal on transferred states) |
| `build_results_page.py` (742) | new engine-move card (section 7) | page from fixture CSVs |
| tests: 40 files, 25 import jackdaw, 6 import `jackdaw.engine`, 18 read `raw_state` (3,138 lines) | every behaviour test ported; 42404f6 fixtures stay as the record; 0.2.3 fixtures recorded on purpose | suite green in `py-rust023` |

**Listed differences (the complete list; anything else is a bug):**
1. **The 0.2.0 rule fixes** (facts section 3; `notes/upstream/jackdaw_spectral_fixes.md` M1-M5 among them), each named at
   the state where parity shows it, with the upstream source line.
2. **Action table version 2 and sampler.** `RerollBoss` (21) and `BuyAndUse` (22) exist in Rust and not in Python: the
   port **removes them from the type mask before enumeration** (so before budget and subsampling), which keeps every
   Python route and index; a test proves the two are never legal through the wrapper and that no other row moves. Joker
   reordering, the 10-free-move cap and refusal truncation exist upstream; the idle mask hides swaps and sorts, and a test
   checks the dead-end counter records any refusal truncation (never reached in the parity runs, or it is a finding). The
   table's subsampler is xoshiro256** instead of numpy: tables that exceed a budget (hand size above 8: 381 combos
   against 218; tables past `MAX_ACTIONS`) keep a different subset. This is upstream's change, listed and measured (how
   many steps in the trajectory runs hit a budget).
3. **Aura gets a choosable target** (owner): one `UseConsumable(entity, card)` / `PickPackCard(entity, card)` per
   editionless hand card, in hand play and inside Arcana and Spectral packs; the mask allows editionless targets only; no
   extra default untargeted action. Vanilla 1.0.1o: `c_aura` config `{}` (game.lua:575), `can_use` needs exactly one
   highlighted editionless card (card.lua Aura branch, about line 1512). Both engines offer Aura untargeted today
   (verified on 0.2.3: `consumable_target_info` = `(0, 0, False)`, default target `[0]`).
4. **Upstream's observation encoder.** `observation_buffer()` is the Rust encoder; its values for the same state differ
   from 42404f6's in places. Classified field by field on at least 200 transferred or trajectory-matched states; the gate
   is "every differing field explained by an upstream change with its source line".

Removed from v1's list: the bounds interim (exact now), `preview_play` raising on refused selections (board edits score
them, section 3), per-board roll correlation (per-hand NOPEEK now). Anything not on this list that differs is a bug that
stops its stage.

## 2. Stages, gates and the council process

**Council process.** Each stage ends with a report under `notes/decisions/rust_port/<stage>.md` (what was built, the parity
tables, the tests, open items). Sol and Opus review it in parallel into `notes/decisions/advisor/rust_port/<stage>_<reviewer>.md`.
Pass needs both. Up to three rounds; what is still open after three goes to the owner. The plan itself passes the same
way (this is round 2). Decision log: `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`.

**Isolation.** `.balatro` and `main` stay on 42404f6 until Stage 6. The port lives in this worktree against
`~/.cache/jdvenvs/py-rust023`; the Python side of the parity harness runs in `~/.cache/jdvenvs/py-42404f6` from a
**frozen checkout** of the pre-port commit (a tag `pre-rust-port` on `main`'s current head and a separate worktree at it),
so the old suite and the old scorer are never run from a tree that is being ported. Candidate `requirements.txt` is
prepared on the branch (Stage 4) and activated on `main` only at Stage 6.

| # | Stage | Builds | Gate (all required) | Box | Agent time |
|---|---|---|---|---|---|
| 0 | **Spike and freeze** | (i) exact bounds by board edit against `Scorer.bounds` combo by combo on 200 transferred non-panel hand-play states, including certain effects (`probabilities_normal >= odds`), Lucky cards, one and two Oops! All 6s, Misprint, Space Joker; (ii) NOPEEK boards: several rolls on one stream, `lucky_mult`, `lucky_money`, `bloodstone`, `space`, on hand-play and shop-origin boards, against Python's `PseudoRandom` sequence; (iii) shop-origin boards built with `from_dict` (phase, blind, counters, candidate jokers as dicts, `_passives`, sort ids) with Hiker bonuses, debuffed cards, scaling and editioned jokers, Planet levels, Oops candidates; (iv) tally jokers (Blue, Steel, Stone, Erosion, Driver's License, plus the audit of 0.2.3's source for every full-deck reader) on the per-hand board; (v) the `debug_add` refill: on which boards it equals the per-hand board bit for bit; (vi) RNG audit: every `pseudorandom` call on the scoring path in `jackdaw-core`, with its key, and the test that a seeded board's streams contain no key or value of the live game; (vii) divergence depth: greedy and greedy-discard on 30 non-panel seeds in both engines, first divergent step and its cause; (viii) the `won` flag at an Ante 8 loss (verified); (ix) the board count and the cost per board and per hand on shop C's real sampling (20 non-panel shop visits regenerated on 42404f6, section 5) | one table "route x case: exact yes/no, cost"; every case exact by some route or listed with evidence; the counts replace v1's forecasts; both reviewers pass | 2 cores, about a day | 2-3 days |
| 1 | **Env layer** | `balatro_wrappers.py`, `evaluate.py`, `sim_smoke.py`, the adapter, the type-mask filter, Aura expansion, the per-step state cache, `_MASK_TABLE`, `game_state().won`, versioned run paths (section 8) | tests: masks (idle, Bell 99 of 218, 21/22 never legal, no all-false mask), tables (full blocks at 500 and 640, index mapping vs Python on transferred states, oversized tables run), rewards and terminals (blind, ante, win at the Ante 8 boss, **loss at the Ante 8 boss is not a win**, truncation, dead end, scripted steps), cache invalidation on reset and on scripted steps, a count of `Game.hand` reads per step; Aura: capacity, pack and held use, no editionless target (masked), editioned first card, each target plays on a clone; trajectory parity T of the plain env (random policy with a fixed action tape) to the first divergence on 30 non-panel seeds; speed table of the **plain env only** | 1-2 cores | 1 week |
| 2 | **Scoring stack** | `rust_score.py`, both `hand_features` passes, `honest_view.py`, `discard_menu.py`, the state-transfer converter and exporter (section 5) | parity A on the regenerated golden walks (2,357 + 2,353 states, non-panel seeds): per-combo totals, bounds, `mismatch_reasons`, menus, hand summary, `menu_hidden`, hidden-card rows and counts bit-equal except at listed rule fixes; converter round-trip invariants; hand-built fixtures for the rare cases (all-hidden hand, middle hidden card, forced hidden card, hidden held effect); part C in play on 300 non-panel games; the honest-menu speed table (here, not in Stage 1) | 2 cores | 1-2 weeks |
| 3 | **Shop C (all arms), teachers, shop view, heads, C3, readouts** | the rest of the inventory | parity A on regenerated shop visits and teacher decisions: per-candidate `best` arrays, valuation vectors, decisions, events, labels, BC inputs, `shop_actions` rows bit-equal; T for greedy + C and lookahead + C on 30 non-panel seeds to the first divergence; every readout script run on both engines on the same non-panel input and compared | 2 cores | 2 weeks |
| 4 | **Tooling, fixtures, candidate install** | `jackdaw_version()`, `data/jackdaw_0.2.3/`, `tests/fixtures/0.2.3/` recorded on purpose, `reevaluate.py` provenance rules, manifests, the page's engine-move card, candidate `requirements.txt` with hashed wheel URLs (section 8), scratch installs on both machines | full suite green in `py-rust023`; the old suite green in the frozen checkout; installed provenance verified on both machines (`version`, wheel hash); smoke and a representative parity subset on the MacBook | 1 core | 3-5 days |
| 5 | **Scripted baselines replayed** (after shop03 closes) | random, greedy, greedy-discard, lookahead, greedy + C, lookahead + C on the 300 panel seeds; the step-0 panel for readouts | rows in `data/jackdaw_0.2.3/`; the paired-by-seed table with divergence depth (section 7); win-rate and blinds intervals; both reviewers | 6 workers, about 2-4 h (forecast) | 1 day |
| 6 | **Activation: pin switch and merge** (the move's "done") | `requirements.txt` on `main`, `.balatro` rebuilt on both machines, worktree rebased, `main` fast-forwarded, notebook entry, README, page | Stages 0-5 passed by both reviewers; suite green in `.balatro` on 0.2.3 on both machines; provenance check; the owner has the URLs | - | 1 day |
| 7 | **Retrain** (decision 1; the first Rust campaigns, on `main`) | each recipe its own pre-registration under `campaign_protocol.md` | the recipes' rows; both reviewers per close-out | 6 workers, 30-40 h (B) or 80-120 h (A), forecasts | weeks |
| 8 | **Follow-on** (not the core) | Spectral v1's env needs (section 9), the Aura upstream PR, decision 2(b) | own authorisations | - | - |

Stages 0-4 overlap with shop03 (8 cores; shop03 uses 6; the port at most 2, no panel, no `data/` writes). Stage 5 waits
for shop03's close. "Done" = Stage 6. "Every baseline replayed" = scripted players exactly (Stage 5) + decision 1's
recipes (Stage 7) + the dated backlog.

## 3. The hypothetical-state route: exact first, fast where proven

**Board (`rust_score.Board`).** From the live `Game`: `to_dict()` (1.35 ms), edit, **`Game.from_dict`** (2.5 ms; works
from any phase; `replace_state` is used only when the phase is unchanged, 1.5 ms). Edits, per caller policy (below):
`phase = "selecting_hand"`; `blind` as the caller's view builds it (shop C: `bl_small` at the ante with `Blind.create`'s
chips; honest and legacy views: the live blind, with `disabled = True` for The Hook only and `forced_selection` cleared
for Cerulean Bell, so every combo scores as `score_hand` scored it; Psychic, Eye and Mouth stay live, because
`score_hand` applied their debuff too); `current_round`
counters as the view sets them (shop C: `hands_left = hands`, since the preview lowers it by one, `discards_left =
discards`, `hands_played = 0`, `chips = 0`; honest view: live values, the engine's own pre-score state; legacy view:
`hands_left + 1`); `areas.jokers` as the candidate set, **copied as dicts** from the live jokers, the shop's
`shop_jokers` or the pack's cards (full `ability`, edition, stickers; new unique `sort_id`s, `next_sort_id` raised);
`_passives` applied to the snapshot's `game` fields by the engine, not by a name table: `debug_add` the candidate on a
throwaway clone, diff its `game` fields (`hand_size`, `probabilities_normal`, slots) against the clone's before, and apply
the deltas to the board's snapshot, as `_passives` runs `add_to_deck` on a scratch dict today; `areas.hand` set
to the **sampled cards as dicts** copied from the pool's own card entries (so `perma_bonus`, `base` history, seals,
editions, enhancements all carry) with new sort ids; `areas.deck` and `areas.discard` per the policy; `run.seed = rng.seed
= "NOPEEK{seed_base+k}"`, `hashed_seed = pseudohash(seed)` (the ten-line Lua hash, copied from 42404f6's `rng.py:269-290`
into `rust_score`), `streams = {}` in independent mode; the live `rng` untouched in copy mode. Scores by
`preview_play(combo)` on a `clone()` of the board; `Score.total`, `chips`, `mult`, `hand_type`, `dollars`.

**RNG contract.** *Copy mode* (legacy pass, `nopeek_check`'s first arm): a clone of the live game carries the live RNG,
so a preview rolls what the real play will roll, which is exactly Python's copy of `gs["rng"]`. *Independent mode*
(shop C, `hand_pool`, `deck_value`, the discard menu, `nopeek_check`'s second arm): one board per sampled hand with its
`NOPEEK` seed from the existing schedule; every candidate board of that hand shares the seed (as `set_rng_mode("independent",
seed_base)` restarts the sequence per candidate), and the pool helpers get the same seeds as the serial path. Tests: hold
the visible state and the hypothetical seed fixed and vary only the live RNG state and the run seed: independent predictions
unchanged, copy predictions follow the live RNG; the seeded board's `streams` after a preview contain only keys the preview
created and no value equal to a live stream's; the Stage 0 source audit lists every scoring-path `pseudorandom` key.

**Bounds (`Scorer.bounds`).** Two boards per hand on boards with a chance effect: *high* = `probabilities_normal = 1e9`,
range fields `min = max`; *low* = `probabilities_normal = 1e-9`, range fields `max = min`, and for every chance joker whose
effect is **certain** at the live odds (`normal >= odds`, e.g. Bloodstone under Oops) its own `odds` set to a tiny value so
it still fires. Lucky cards have fixed odds in code (5 and 15): certain only at three Oops; Stage 0 measures whether the
low board can express it (if not, that case is listed with its count, exactly as the Python docstring lists its own
limits). When the low pass requests no roll (deterministic board) `high = low`, as today: the classifier is the Stage 0
audit's key list, and a test asserts that for every board classed deterministic the shared and per-hand results are
bit-equal. Gate: `rust bounds == Scorer.bounds` per combo on the transferred states.

**Per-caller policies (Sol 5): which counts are frozen, which follow the hand.**

| Caller | Deck / discard on the board | Hand | Counters | Blind |
|---|---|---|---|---|
| Honest view (`score_bounds`) | live deck and discard | live hand minus face-down cards (visible-only board; combos mapped back through `visible`) | live (engine lowers `hands_left`; The Tooth charged by the real press-play, which is what the honest view patched in) | live; The Hook disabled; Bell flag cleared |
| Legacy pass | live | live hand | `hands_left + 1`; The Tooth: the legacy view saw the pre-charge money, so the board's `dollars` is raised by `len(combo)` **before** the preview, so the charge lands on Python's value (Bootstraps reads money during scoring; a patch after the preview could not change a score already computed) | live, as above |
| Shop C `Valuation` stage 1 | Python's `scoring_view` counted the **whole composition** (`playing_cards_count`, `steel_tally`, `stone_tally`, `enhanced_card_count` over deck + hand + discard) while `deck_cards_remaining = len(deck)`. On a shop-origin board the live hand is empty and the deck is the whole composition, so Python read 52 for Blue Joker and counted each card once in the tallies; a Rust board with the sampled cards added as copies counts them twice (Steel, Stone, Driver's License, enhanced count), and a deck rebuilt as composition minus the sampled cards reads 44 for Blue and `starting_deck_size - playing_cards_count` differently for Erosion. **No single board edit matches every reader in the shop**; in hand play the live deck happens to match both. Rule: Stage 0 (iv) produces a per-joker table (Blue, Steel, Stone, Erosion, Driver's License, and every other full-deck reader the source audit finds): for each, the board edit that makes its count equal Python's on shop-origin and hand-play boards (e.g. padding the deck with base dummy cards for Blue while the tallies see one copy, with Erosion's offset handled in the same row), or a **listed residual with its measured size** when two readers on one board cannot both be matched. No plan-level claim that "every count equals Python's" | sampled | shop C's view | `bl_small` at the ante |
| Discard menu | the unseen deck's composition as Python draws it | kept + drawn | honest | honest |
| Lookahead | the lookahead's own remaining deck per node | its hand per node | `prepare_state`'s | live |
| `BoardSequence` (stage 2) | pool as Python | sequence hands | per round | `bl_small` |

Any non-zero difference that is not a listed rule fix takes the exact path; there is no chip tolerance anywhere.

**The fast refill (`clone` + `debug_add`) is an optimisation only**, allowed on a board when Stage 0 (v) proves bit-equality
with the per-hand `from_dict` board for that board class: deterministic (no scoring-path RNG key reachable), every sampled
card's dict carries default per-card fields (no `perma_bonus`, default `base`), and no tally joker. Then one board per
candidate set and 17 us per hand; otherwise 2.5 ms per hand. The gate test runs both routes on every parity board.

**`BoardSequence` (shop C stage 2).** Real play on the board: `hands_left` set, each hand of the sequence placed as
dicts by a snapshot re-edit (never the engine's own deal), played for real on the board (`step(PlayHand)`), and the round
ended by the engine itself (the last play with the blind's `chips` set low enough to be beaten, so the engine runs its own
end-of-round joker effects: Popcorn, Gros Michel, Golden Joker, Rocket, Cloud 9, Egg, Turtle Bean). The engine's round
end also pays the blind reward, interest and the hands-left bonus, which Python's `end_round` never returned (joker
payouts minus rentals only): the port reads the joker payouts from the step's record (`last_play` / the `dollars` delta
minus the blind, interest and hands-left amounts, each known from the state) and compares that. The next round's hands
come from the sequence's dicts through a re-edit, not from `SelectBlind`. Python modelled no card destruction or
creation; the Rust board does them for real, so parity A compares `dollars`, removed jokers and mean score per hand and
classifies each difference; where Python's shortcut differs from the engine, the port neutralises it on the board
(removing created cards, restoring destroyed ones between hands) so the output equals Python's, or lists the residual
with its reproducer.

**Scoring compatibility layer (Sol 6).** `preview_play` is a real play: it lowers `hands_left`, charges The Tooth,
runs The Hook's discards, increments `times_played`, applies boss restrictions and refuses illegal selections.
`score_hand` did some of that itself (the blind's hand-debuff check: Psychic, Eye, Mouth score 0 on both engines,
verified in both venvs) and none of the rest. The layer, one item per effect, each with a transferred-state test:
`hands_left` (above); The Tooth (the honest view wants the charge, the legacy view does not: `dollars + len(combo)` on the
legacy board before the preview); The Hook (`disabled = True`: Python never modelled the discards; the honest view's
`the_hook` mismatch reason stays as a label); Cerulean Bell (`forced_selection` cleared, verified: Python 16, Rust 16
after the edit, refused before); Psychic, Eye, Mouth (no edit; a test asserts the 0s agree); `times_played` (no scoring
reader in either engine; audited in Stage 0); post-scoring effects (Glass break, 8 Ball, card creation) happen on the
clone and are discarded. `evaluate_hand(played).scoring_cards` (greedy-discard's keep set, `baselines.py:220`) is reimplemented over
`CardView`s as the plain poker evaluator it was, not replaced by `Game.scoring_cards` (which includes Stone and Splash);
a test covers Splash, Stone and hand-detection jokers (Four Fingers, Shortcut, Smeared) against the Python evaluator on
transferred hands.

## 4. The env layer and the action table

Measured (v1): fast path 61,000 steps/s random play; jackdaw's Python-table path through a **composition adapter**
(`isinstance(adapter_factory(), DirectAdapter)` selects the fast path; a wrapper object is not a `DirectAdapter`)
6,900 steps/s with upstream's defaults and `Discrete(640)` with 218 + 218 full blocks when our three patches are applied
(verified); the Python engine 2,269 steps/s. Primitive costs: `clone` 1.6 us, `action_mask` 0.3, `observation_buffer`
0.8, `env_view` 1.6, `hand` view 185 us, `to_dict` 1,353 us, `from_dict` about 2,500 us.

**Design.** `make_base_env` passes `adapter_factory=PyAdapter` (delegates to a `DirectAdapter`); the live `Game` is
`env._inner._adapter.game`. A subclass `CompatGymEnv(BalatroGymnasiumEnv)` overrides `_enumerate_actions(mask, info)`:
clears `type_mask[21]` and `type_mask[22]` (the mask arrays are writable views), expands Aura (`UseConsumable` /
`PickPackCard` whose consumable key is `c_aura`: one entry per editionless hand card, in place of the single entry, no
default action), then calls the base enumeration, so budgets and the subsample see the compatibility table. `set_action_space`
rebinds `_jw.MAX_ACTIONS` **and** `_jw._MASK_TABLE`. `RunWrapper` keeps one per-step `StateCache` (phase, ante, dollars,
won via `game_state`, `hand` view read once and only in hand play, `forced_card` from `ActionMask`), invalidated on every
`reset` and on every step including scripted ones; `HandSummaryWrapper` and `ShopActionsWrapper` read the cache. Terminal
truth is `game_state(game).won` and `.done`.

**Gates (Stage 1).** Masks: idle types never legal; Bell keeps the 99 combos with the forced card; no all-false mask;
21/22 never legal and their removal moves no other row (index mapping against Python's table on transferred states, at
500 and 640 slots, with oversized tables and forced selection); invalid masks never fall back to a suppressed action.
Rewards and terminals: `r_blind`, `r_ante`, `r_win` at the Ante 8 boss (`end_on_win` and our wrapper agree), `r_loss`,
`r_truncation`, dead end, `max_agent_steps`, scripted steps carry no step cost, action counts. Aura: capacity, held use,
pack use, no editionless card (masked), editioned first card, each target executes on a clone and the resulting hand
matches vanilla's rule; the shop view's row and the heads' cap handle the expanded entries. Cache: a test counts `Game.hand`
reads per step (at most one) and checks invalidation after reset and scripted steps. Trajectory parity T (section 5) of
the plain env. Speed table of the plain env only; the menu env's table belongs to Stage 2.

## 5. Parity: the acceptance contract

Three parts; all three are required for the stages they cover; no feature may be "skipped and reported": an uncovered
feature blocks its stage.

**T. Trajectory parity (same seed, both engines).** Both engines open identically on a seed (coordinator and Opus probes).
For each scripted player (random with a fixed action tape, greedy, greedy-discard, lookahead, greedy + C, lookahead + C)
and for the ported wrapper stack, run the same **non-panel** seeds (30 per player in Stages 1-3) on 42404f6 (frozen
checkout, `py-42404f6`) and on 0.2.3, exporting per step: observation (every key), hand summary and menus, mask, table,
reward, terminal and truncation flags, counters, the chosen action, shop C's valuation vectors and events, the lookahead's
options. Compare step by step until the first divergence; classify it (listed rule fix with source line; listed difference
2-4; bug). Report the divergence-depth distribution. A divergence not classified blocks the stage.

**A. Transferred-state parity (the converter).** `py_state_to_snapshot(raw_state)` maps the Python engine's state onto
`jackdaw.snapshot/1` (`areas`, `blind`, `game`, `hands`, `current_round`, `round_resets`, `rng.streams` as key -> value,
`run`, `sim`); `Game.from_dict` validates it. Inputs are **regenerated, not held**: the golden walks' states exist only
while `py-42404f6` replays them, so the harness exports each `raw_state` and every Python answer (scores, bounds,
`mismatch_reasons`, menus, observations, masks, tables, valuations, decisions, labels) as JSON-safe records from the frozen
checkout, and the port answers the same questions in `py-rust023`. Recorded trajectories are regenerated with the
**original policy checkpoint, env flags and action tape**, never from the game seed alone (a learned hand player's game
is not reproducible from the seed). Converter invariants: round-trip (`from_dict(to_dict(from_dict(x)))` stable), a
field audit listing every source field and its target (unmapped fields are a stage finding, not a skip), `state_hash`
stable across a no-op edit. Coverage is mandatory by feature and phase: every action type, every boss kind (debuff,
restriction, face-down), face-down cards (middle position, all hidden, forced hidden, hidden held effect), every random
joker and card, Oops, tally jokers, Hiker-touched decks, editioned and sticker jokers, full slots, Negative jokers, packs
of every kind, vouchers, tags, Ante 8 wins and Ante 8 losses, dead ends, oversized tables. Hand-built fixtures fill what
the walks do not reach. Gated outputs: per-combo totals and bounds, menus, hand summary, every observation key (shape,
dtype, value, row identity, center-key mapping), masks and tables (order and index), rewards and terminals, sampled hands,
per-candidate valuation vectors and `best` arrays, teacher options and labels, shop decisions and events, readout outputs.

**B. Matched boards built independently** (`GameBuilder` on Rust, injection on Python): the converter's honesty check,
20 boards including the random, tally and restriction cases.

**C. In play.** 300 non-panel games of each ported recipe env with the score check on: the engine's actual score inside
the menu's bounds every time (`score/mismatch_unexplained = 0`), dead ends and refusals 0.

**No panel or pilot seed** (100000-100299, 200000-200029) is used by any port diagnostic or parity input; regenerated
inputs use fresh non-panel seeds (Opus 7b).

## 6. Networks

No trained network transfers (per-index logits, table version 2, different observation values). No fine-tuning of 42404f6
networks on Rust. Option B's chain and its forecasts are v1's section 6 (about 30-40 box-hours; the whole chain 80-120);
each step is its own pre-registration on `main` after activation, judged within 0.2.3, with the Python twin's row quoted
unpaired beside it and the paired-by-seed scripted players as the shared reference.

## 7. Baselines, the version break and reporting

**Replayed exactly (Stage 5):** random, greedy, greedy-discard, lookahead, greedy + C, lookahead + C on the panel.

**Version break.** `jackdaw_version()` = `importlib.metadata.version("jackdaw")`; `data/jackdaw_0.2.3/`,
`tests/fixtures/0.2.3/`; old folders, CSVs, checkpoints and fixtures immutable. `reevaluate.py`'s ROWS gains an
engine-version column (provenance), and a model replays only when its recorded version equals the installed one;
rows of other versions are listed as "recorded on <version>, not replayable"; a model without recorded provenance
**fails** the run (no silent skip). Run manifests: section 8.

**Reporting, modelled on entry 37, with pairing where it exists.** Games open identically, so the scripted players pair
**by seed**: the entry's table gives, per player, the 42404f6 mean and the 0.2.3 mean with CIs, the paired by-seed
difference with its CI, wins before and after as seeds won and as games won with intervals, and the **divergence depth**
(the step and blind at which the two games first differ, distribution per player, with the rule fix behind each class of
divergence). The entry says plainly that M1-M5 cannot be the cause of any move in these rows (shop C never opens a
Spectral pack); the candidates are the Red Deck rule fixes of facts section 3 and the sampler, and each attribution rests
on a transferred-state check, not on inference. Speed tables from Stages 1-3 beside entry 37's. "Every recorded number
stands on its version; new agents train and are measured on 0.2.3." The page gets a new card, "Engine move: jackdaw 0.2.3
(Rust)", with that paired table and the divergence depth; the two existing upgrade cards stay; `UPGRADES` is not extended,
because `upgrade_table` pairs trained agents by name and none has rows on both.

## 8. Install, provenance and versioned artefacts

`requirements.txt`:
```
jackdaw @ https://github.com/TylerFlar/jackdaw-balatro/releases/download/v0.2.3/jackdaw-0.2.3-cp312-abi3-manylinux_2_28_x86_64.whl#sha256=<hash> ; sys_platform == "linux"
jackdaw @ https://github.com/TylerFlar/jackdaw-balatro/releases/download/v0.2.3/jackdaw-0.2.3-cp312-abi3-macosx_11_0_arm64.whl#sha256=<hash> ; sys_platform == "darwin"
```
(the hash in the URL fragment is enforced by pip and uv; the Linux hash is `07d093d1...1025a8` per the facts, the macOS
one recorded when downloaded; "never install `jackdaw` from PyPI"). Stage 4 installs into scratch venvs on both machines,
verifies `version` and the wheel hash from `direct_url.json`, runs the suite, a smoke and a representative parity subset;
Stage 6 activates on `main`. Versioned artefacts: new runs under `runs/jackdaw_0.2.3/<name>/`, logs under
`logs/jackdaw_0.2.3/`, teacher data under `data/jackdaw_0.2.3/teacher/`; every run writes `manifest.json` (wheel URL and
hash, engine version, `ACTION_VERSION`, observation layout version, project commit, env flags, source checkpoint and its
version) and refuses to overwrite an existing folder. `reevaluate.py`, `scripted_shop.py --record` and the panel scripts
read provenance from the manifest.

## 9. Aura and the Spectral v1 needs

Aura is core (listed difference 3; section 4 gates). The Spectral v1 needs (pack-card identity from `Game.pack_cards`
keys, held-consumable rows from `Game.consumables`, targeted actions for the five Spectrals that have them, Ectoplasm
masking by key) are follow-on with their own pre-registration; the same `Game`-view wrapper serves them. **Correction to
`spectral_cards.md` section 3:** Aura is one untargeted action on both engines today.

**Upstream Aura PR** (authorised; filed when both reviewers agree): mask + enumeration through `consumable_target_info`,
regression test citing game.lua:575 and card.lua's Aura branch, `ACTION_VERSION` bump per CONTRIBUTING.

## 10. Cost and risks

Agent time about 6-8 weeks for Stages 0-6 (full scope, exact routes, the converter and the parity exports are the long
poles), plus up to three review rounds per stage. Box: Stages 0-4 at most 2 cores; Stage 5 about 2-4 h; Stage 7 per
decision 1. Speed is **not** part of "done"; forecasts: shop C per visit about 0.12-0.4 s against 0.33 s today depending
on the share of boards that take the exact per-hand path (Stage 0 (ix) measures it), honest-menu recipes about 1.2-1.6x
on deterministic boards and slower on random boards (two extra loads per hand-play decision, about 5 ms), plain env 3x.

Risks and their handling: the exact route is slower than today on random or Hiker-touched boards (accepted; decision
2(b) is the remedy later); a converter gap (a stage finding; part B and hand-built fixtures fill it; the field audit shows
what is unmapped); an unclassified difference (stops the stage; `diagnosing-bugs`; upstream report if the engine is wrong);
reviewers disagree after three rounds (owner); shop03 and the port collide (separate venvs, worktrees, no `data/` writes,
the campaign log says who holds the box); the Lucky-at-three-Oops low bound (listed with its count if Stage 0 cannot
express it); `BoardSequence` residuals (listed with reproducers if neutralisation fails).

## 11. Upstream contributions

Authorised: the Aura PR (section 9). Needing the owner (decision 2): the `preview_play` RNG-modes issue (not needed by the
port now), a `set_area` setup op (hand and deck setter; would turn the 2.5 ms per-hand load into microseconds), runtime
`GymEnv` table options (would reopen the Rust fast path). Drafts and measurements can be prepared without filing.

## 12. Checks of the facts (v1's list stands; additions)

Verified in v1: no hand or RNG setter in the API; `apply_setup` ops; the fast path ignores module patches; the Python-table
path honours our three patches (Discrete 640, 218 + 218 blocks); 42404f6 has no `_MASK_TABLE`; 23 action types, ids 0-20
unchanged; wheel `direct_url.json` lacks `vcs_info`; Aura `(0, 0, False)`; CHANGELOG claims; the micro-timings.

Added in v2 (probes ADVBOSS1, ADVBELL1, ADVACRO1 on 0.2.3; ADVPY on 42404f6 through the project's own `pure_score`):
Python's `score_hand` scores a one-card play under The Psychic 0, a repeated hand type under The Eye 0 and a non-`only_hand`
play under The Mouth 0, as Rust's live preview does (Psychic 0), so those bosses need no edit, and `disabled = True` would
have broken parity (it gives 22); Python scores a Cerulean Bell combo without the forced card (16) where Rust refuses, and
clearing `ability.forced_selection` makes Rust score it (16); `current_round.hands_left` edits drive Acrobat (16 at 4, 48
at 1), so the legacy view's `hands_left + 1` is a board edit. Coordinator's probes: exact bounds
(13 / 318 / 78), same first deal (8 of 8 on two seeds). Council probes relied on: `perma_bonus` not carried by `debug_add`
(215 vs 15), shop-phase `debug_add` goes to the deck, `replace_state` refuses a phase change, `from_dict` works (2.47 ms),
NOPEEK boards roll Python's values (5, 12).

Corrections to the facts (v1's 1-6 stand: per-board vs per-hand cost; `_MASK_TABLE`; `won` at an Ante 8 loss; the 185 us
hand read; visit counts; loaded-box timings) plus: **"a seed deals a different game on 0.2.3" is wrong at the start of a
game** (facts lines 28 and 187): the opening is identical; games diverge only where a rule fix or RNG consumption differs.

## 13. Response to council round 1

| # | Objection (short) | Disposition | Change made (section) | Evidence for any rejection |
|---|---|---|---|---|
| Sol 1 | Restore full scope; no cuts; no encoder-row drop; inventory with gates incl. readouts | **Accepted** | decision 5 removed; section 1 inventory covers every module, CLI and test with a gate; encoder rows rebuilt only; readouts before activation | - |
| Sol 2 | Remove the sampled-bounds interim; faithful low/high is a Stage 2 prerequisite | **Accepted** (resolved by Opus 1's route) | section 3 "Bounds": exact by board edit, gated combo by combo against `Scorer.bounds`; `menu_random` and decision 3 gone | - |
| Sol 3 | Preserve the RNG contract: copy mode for legacy, independent `NOPEEK` per hand with the existing schedule; per-hand snapshot fallback; tests varying only live RNG and run seed; audit all read streams; delete the "unbiased, higher variance" claim | **Accepted** | section 3 "RNG contract" and "fast refill is an optimisation only"; Stage 0 (ii), (vi); the claim is gone | - |
| Sol 4 | Boards from an actual shop with full card and candidate state via `from_dict`; restore `_view`'s inputs and `_passives`; candidates constructible from offers; Stage 0 on shop-origin boards | **Accepted** | section 3 "Board" (from_dict, dict-copied jokers and cards, counters, blind, passives, sort ids); Stage 0 (iii) | - |
| Sol 5 | No "few chips" tolerance; per-caller tally semantics; test tally jokers incl. Driver's License and sampled cards elsewhere | **Accepted** | section 3 policy table and "no chip tolerance anywhere"; Stage 0 (iv) with the source audit of full-deck readers | - |
| Sol 6 | Scoring compatibility layer for pre-score effects, Tooth, Hook, boss restrictions, times-played; keep scores of masked combos; own evaluator instead of `scoring_cards` | **Accepted** | section 3 "Scoring compatibility layer": Hook disabled, Bell flag cleared, Tooth pre-charged on the legacy board, `hands_left` edits; Psychic, Eye and Mouth need no edit because `score_hand` applied their debuff too (measured in both venvs: 0 and 0); own evaluator for the keep set; v1's listed difference 5 removed | - |
| Sol 7 | Keep hidden-card observation positions; gate the whole observation contract; rare hidden cases | **Accepted** | section 1 (menus row), section 5 A coverage (middle, all-hidden, forced hidden, hidden held effect), listed difference 4 for upstream encoder values with field-by-field gate | - |
| Sol 8 | Parity as an acceptance contract: mandatory coverage, converter invariants and field audits, regenerate with original checkpoints and tapes, gate rewards/terminals/wins/losses/tables/observations/valuations/labels, no "skip and report" | **Accepted** | section 5 rewritten (T, A, B, C; coverage list; invariants; regeneration rule; Ante 8 wins and losses) | - |
| Sol 9 | Handle 21/22 before budget and subsampling; freeze enumeration semantics at 500 and 640; Aura tests; audit all 23 types | **Accepted** | section 4 (`CompatGymEnv._enumerate_actions` clears the type mask before enumeration; Aura expansion there; gates listed); listed difference 2 names the sampler change | - |
| Sol 10 | Stage consistency; frozen old checkout; candidate vs activated requirements; versioned runs/logs/teacher data with manifests and overwrite refusal; provenance-based skipping with failure on unknown; hashes enforced; smoke and parity before activation; win-rate intervals | **Accepted** | section 2 isolation and stage table (honest-menu speed moved to Stage 2; Stage 4 = candidate, Stage 6 = activation); sections 7 and 8 | - |
| Sol 11 | Three-round council rule; separate owner decisions from settled requirements; no re-permission for the Aura PR; one consolidated owner round on real choices | **Accepted** | header and section 2 (three rounds); decisions reduced to the two real choices; Aura filing stated as authorised | - |
| Opus 1 | Exact bounds by board edit; edges (certain effects, Lucky, Space); Stage 2 equality gate; speed cost reported | **Accepted** | section 3 "Bounds" (odds edit for certain effects, Lucky limit measured, deterministic classifier gated); Stage 0 (i); section 10 cost | - |
| Opus 2 | `NOPEEK` seeding per hand with empty streams; leak detector rewritten; `best` arrays bit-identical | **Accepted** | section 3 "RNG contract"; Stage 3 gate (`best` arrays bit-equal); `pseudohash` copied into `rust_score` | - |
| Opus 3 | Same opening on both engines: divergence-depth run, trajectory parity, paired by-seed reporting; delete "no game pairs" | **Accepted** | Stage 0 (vii), section 5 T, section 7; the phrase is gone everywhere; facts correction added (section 12) | - |
| Opus 4 | Shop-phase boards: `from_dict`, phase, blind, counters, candidate jokers as dicts, passives, sort ids, each with a Stage 0 test | **Accepted** | section 3 "Board"; Stage 0 (iii) | - |
| Opus 5 | Tallies: name every full-deck reader; `perma_bonus` boards and tally boards take the exact path unconditionally; no tolerance | **Accepted** | section 3 policy table: `perma_bonus` and non-default card fields always take the per-hand `from_dict` path (cards as dicts); for the full-deck readers the plan states the shop-board conflict (no single deck edit matches Blue and the tallies at once) and requires Stage 0 (iv) to produce a per-joker table: an edit proven exact, or a listed residual with its measured size, as Opus proposed; no tolerance | - |
| Opus 6 | (a) rebuild encoder rows only; (b) list and classify upstream encoder values on 200+ states; (c) score Bell slots the Python way, settle The Psychic | **Accepted** | (a) section 1; (b) listed difference 4; (c) section 3 compatibility layer: Bell scored by clearing the flag (Python 16 = Rust 16); The Psychic settled by measurement in both venvs (Python 0 = Rust 0, no edit) | - |
| Opus 7 | (a) three rounds; (b) no panel seeds in Stage 0 or part A; (c) sha256 in the URL fragment | **Accepted** | header and section 2; section 5 last paragraph and Stage 0 (ix) regenerates non-panel visits; section 8 | - |

Rejected: none. One item answered differently from a reviewer's wording: Opus Q5 item 5 recommended taking C2/C2s/D2
and C3 to the owner as cuts; the coordinator's rule for v2 is "port everything", so they are ported (section 3
`BoardSequence`, section 1 C3 row).

RECOMMENDATION (v2): GO, one-to-one, in eight stages with Sol + Opus gates (three rounds, then the owner): (0) a one-day
spike that proves, case by case, exact bounds by board edit, exact `NOPEEK` RNG per hand, `from_dict` shop boards with full
card and candidate state, the tally and refill equalities, the RNG source audit, and the divergence depth of same-seed
games; (1) the env layer on jackdaw's Python-table path with types 21/22 removed before enumeration, Aura expanded, one
state read per step, `game_state().won` and `_MASK_TABLE`; (2) the scoring stack with exact bounds, both view passes and the
state-transfer harness; (3) every shop C arm, the teachers, views, heads, C3 and the readouts; (4) version-named data,
fixtures, provenance manifests and hashed wheel URLs prepared on the branch; (5) the six scripted players replayed and
reported paired by seed with divergence depth; (6) activation on `main`; (7) the retrain chain per the owner's decision 1;
Spectral v1 and further upstream filings follow on. Two owner questions remain: the retrain scope and any new upstream
filing.
