# Review of `build_plan.md` (card choice and card order on A2) — Neon (16 Dec 2026)

Score for "build as written": **5/10** — the unified `Pending` architecture, stepped moves, and no-AO baseline are sound,
but six concrete blockers below will crash training/evaluation, break the flag-off checks, or corrupt readouts if built
verbatim. All six have small, surgical fixes.

## Blockers

### 1. Arm B's unflagged round-end selling breaks `golden_v123` and A2's 15M twin, and `v3_eval` refuses A2 on `v2_digest`
- **Problem:** `build_plan.md:48, 134-135, 144-145` gives B `Flag: none`, drops compat edit (e) (round-end selling), yet
  requires `golden_v123.py` byte-identity with flags off and A2's 15M twin to match 37/600 game-for-game on the new job
  copy. Dropping edit (e) without a flag changes `table_tuples` and `action_masks` in every `RoundEval` state with held
  jokers/consumables, and exposes untrained `action_net` indices `1+` at `RoundEval` (outside `shop_phase`) to A2.
  Separately, `v3_eval.py` refuses to evaluate A2's 15M checkpoint on any checkout that edits `native/` or `V2_SOURCES`
  because `public_view.digest()` hashes them byte-for-byte.
- **Evidence:** `table.rs:195-197`; `compat_env.py:320-321`; `v3_policy.py:70-73, 208-213`; `v3_eval.py:256-262`;
  `public_view.py:619-641`; `jobs/v3a2/run/runs/jackdaw_0.2.3/v3_0_short_s1/manifest.json:77` (`v2_digest: 72f24886...`).
- **Smallest fix:** Gate round-end selling behind an off-by-default `--round-end-sell` (`argparse.SUPPRESS`) flag used by
  B/T/O/M/J (or drop round-end selling from B). For the A2 15M regression check on the new job copy, add an explicit
  opt-in `--allow-old-digest` flag (recorded in `v3_eval.json`) or run the 200-deal check via a dedicated test, and keep
  normal `v3_eval` refusing digest drift.

### 2. `V3Policy` NEG-fill kills M/J in Shop and Packs, and `*_refs` / sub-step gating are underspecified
- **Problem:** In `Shop` and `PackOpening`, `V3Policy._logits_from_latent` overwrites every action without a `shop_refs`
  row to `NEG = -1e8`. Because `shop_refs_v3` populates only types 5–14 and 22, Arm M's `Move hand card` (in Packs) and
  Arm J's `Move joker` (in Shop and Packs) — both the begin entry and `From`/`To` sub-steps — will be wiped to `-1e8`
  unless `move_refs` covers them and runs **after** the NEG-fill. In `SelectingHand`, opening the shop-head gate for T
  must NOT apply NEG-fill at top level (that would wipe PlayHand/Discard). Additionally, `V3ActorExtractor` and
  `V3CriticExtractor` flatten every key not in `ROW_KEYS` (so `order_refs`/`move_refs` would blow up both trunks), and
  `slot_layout` ignores the table, so without a small flattened `substep` obs key both `slot_head` gating and critic
  Markov state break during pending sub-steps (the plan specifies a state key only for M/J's `MoveGuard`).
- **Evidence:** `v3_policy.py:45-47, 70-73, 105, 114, 211-216`; `shop.rs:865`; `slot_head.py:63-74`; `build_plan.md:93-95, 108-121`.
- **Smallest fix:** Add `order_refs`/`move_refs` to `ROW_KEYS`; add one small flattened `pending` key (gated on the arm
  flag) to gate `slot_layout` off on sub-steps and keep actor/critic Markov; apply `shop_head` with NEG-fill only in
  `Shop`/`PackOpening` (plain `index_put` in top-level `SelectingHand`); apply `move_head`/`order_head` `index_put`
  **after** NEG-fill, explicitly covering `Move` begin and `PlayNow`.

### 3. `shop_cards` is all zeros outside Shop/Packs, and 8-row `hand_card`/`joker` caps crash on >8 cards/jokers
- **Problem:** `build_plan.md:120` reads M's hand cards from `shop_cards` (32 rows), and `build_plan.md:93-95, 108` read
  hand card rows for T and O in `SelectingHand`. Today `shop_refs_v3` returns all zeros outside `Shop`/`PackOpening`.
  Meanwhile `obs["hand_card"]` and `obs["joker"]` hold only 8 rows on A2, while `table.rs` enumerates all `n_hand` cards
  (9–14 cards occurred in 531/9,443 probe hand decisions) and Negative jokers can exceed 8 jokers. Indexing
  `hand_card[pos]` in O or `joker[pos]` in J without a guard will crash mid-night with `IndexError`.
- **Evidence:** `shop.rs:851-853`; `rust_shop_view.py:396-397, 475`; `v3_shapes.py:13, 23`; `table.rs:206-209`; `move_share.md:54`.
- **Smallest fix:** Populate `shop_cards` (32 rows) in `SelectingHand` under flags T/O/M directly from `game.gs.areas.hand()`
  in Rust (avoiding full `game.snapshot()` JSON serialization on every hand step), read O's card rows from `shop_cards`,
  and guard/clamp or sentinel-pad indices past 32 hand cards (T/O/M) and 8 jokers (J).

### 4. `MoveGuard` dead-ends to an instant loss at `n = 2`, and M's Sort buttons re-open run01's stall loop
- **Problem:** With 2 jokers (common in Antes 1–3) or 2 hand cards, after 1 move (`From(0)->To(1)`), `moves_this_decision`
  is `1 < 4`, so `Move` is offered again. Picking `Move` -> `From(1)` leaves only `To(0)`, which the exact-undo mask
  clears -> empty mask with no cancel step -> dead end -> instant episode loss (`-1.0`) under reward v3. Also,
  `MoveGuard` (`build_plan.md:64`) stores `(area, sort_id, to)` instead of `from` (`to` is already excluded as the
  current slot). Separately, unmasking Sort buttons in M while resetting the 4-move cap on "any non-move action" lets
  the agent repeat `SortHandRank` or alternate `Sort`/`Move` forever at zero step reward (run01's exact stall).
- **Evidence:** `build_plan.md:64, 83, 114-117`; `balatro_wrappers.py:447-454`; `obscompat.rs:667-682`; `code_survey.json:816`.
- **Smallest fix:** Store `(area, sort_id, from)` in `MoveGuard`; when `n == 2`, cap `Move` at 1 per decision (mask
  `Move` begin once `moves_this_decision >= 1`). Either drop Sort buttons from M (cleanest single-change arm) or count
  them against the 4-move cap and mask the active sort mode.

### 5. Arm T crashes on Death restore in closing packs and on Cerulean Bell targeting
- **Problem:** (a) `build_plan.md:92` moves Death's copied card back after applying Death. When Death is the only or last
  pick of an Arcana pack, `PickPackCard` closes the pack, returns the hand to the deck, and transitions to `Shop` or
  `BlindSelect`; calling `SwapHandLeft` afterwards raises `IllegalActionError`. (b) Under Cerulean Bell, the engine always
  prepends forced card `f` to `highlighted` and checks `min <= highlighted.len() <= max` (Aura requires `highlighted == [f]`
  and `f.edition.is_none()`). Tracking `picked.len()` instead of `|picked ∪ {f}|` lets the agent select `max` non-`f`
  cards (`highlighted.len() = max + 1` -> `IllegalActionError`) or enter Aura when `f` has an edition (no legal finish).
  Pre-seeding `picked = [f]` would block `f` from being Death's source (`build_plan.md:82`).
- **Evidence:** `jackdaw-core/src/packs.rs:258-272, 297-329`; `jackdaw-core/src/action.rs:257-279, 376-384`;
  `jackdaw-core/src/consumables.rs:241-250, 278-287`; `jackdaw-env/src/action.rs:310-314`.
- **Smallest fix:** Restore Death's swap only if `phase` is still `SelectingHand` or `PackOpening` and hand length is
  unchanged. Under Bell: offer Aura only if `f.edition.is_none()` (single-step `[f]`); auto-target `[f]` for non-Death
  `max == 1`; count `|picked ∪ {f}|` for `max >= 2` (always sending explicit `[f, ...]` so `to_engine` never invokes
  `default_targets`); for Death, allow pick 1 = `f` then any `c != f`, OR pick 1 = `c != f` then pick 2 = `f` only.

### 6. Reusing action types `(0, 11, 14, 15-20)` for sub-steps corrupts every evaluation stream and readout
- **Problem:** Every recorder on the Python evaluation route reads `table[a].action_type` on every `env.step(a)` assuming
  the step executed that engine action. Reusing type `0` in O makes `BlindRecorder._hand` log stale `last_score` up to 5x
  per hand and inflates `MechanicsWrapper`'s `PlayHand` and `hand_decisions_over_8`. Reusing types `11`/`14` in T inflates
  `MechanicsWrapper` (`UseConsumable`, `PickPackCard`, `UseConsumable/Tarot` — T's primary readout!), `HandEventWrapper`,
  and `play_seed`'s `events`/`record_action` by 2–4x per targeting use.
- **Evidence:** `build_plan.md:76-77, 138`; `blind_recorder.py:105-124`; `v3_eval.py:117-168`; `rust_shop_panel.py:112-127`;
  `rust_scripted_shop.py:2330-2357`.
- **Smallest fix:** Expose an explicit `info["substep"]` / committing-step flag (or move v3 evaluation to `NativeEnv`, see
  Q1) and gate `BlindRecorder`, `MechanicsWrapper`, `HandEventWrapper`, `play_seed` events, and `RunWrapper._action_counts`
  to log game actions only on committing steps.

## Answers to the four council questions

1. **Build twice vs native evaluation:** Move v3 no-AO evaluation (`B, T, O, M, J`) to a thin `NativeEnv`-backed runner in
   `v3_eval.py` and build each arm **once** in Rust. With AO1 and all legacy shop rules gone, `NativeEnv` already exposes
   `snapshot()`, `table_tuples()`, `step()`, and `info` (`native_env.py:142-160`), eliminating 4× Python-twin parity risk
   and recorder patching; validate the native eval runner game-for-game against the Python route on Arm B.
2. **Sub-step discounting under `gamma = 0.99`:** Skip discounting (`gamma_t = 1.0`) on non-committing sub-steps (SMDP GAE)
   rather than treating them as `0.99`-discounted PPO steps. A 3-step move pays `1 - 0.99^3 ≈ 3%` of all future return
   just to reorder one card, and O pays `~3%` to order 4 cards over `PlayNow` — a built-in penalty against using O/M/J
   (small for T at ~0.2 uses/game, large for O/M/J); gating `gamma_t = 1.0` on `info["substep"]` keeps B's game-level
   horizon identical and is bit-identical with flags off.
3. **Exact-undo mask + cap of 4 enough against loops?** Enough to prevent stalls/truncations once `n = 2` is capped at 1
   move and Sort buttons cannot reset the counter (Blocker 4), because worst-case waste is bounded at 12 sub-steps per
   decision. Two-move cycles (`n >= 3`) and early random entries at `RoundEval` (1 Move vs 1 CashOut = 50% at init) will
   still occur — especially if Q2 sets `gamma_t = 1.0` on sub-steps — so keep the planned cycle/cap-hit readouts.
4. **Compare at equal steps (15M) or equal games?** Compare at **equal PPO steps (15M)** as the primary comparison so all
   arms share compute, gradient updates, and the 30M LR/entropy schedule point, and report games played and steps/game
   alongside (note: O adds ≥1 step per 2+ card play, so it will play noticeably fewer games in 15M steps — unverified exact
   ratio until smoke).
