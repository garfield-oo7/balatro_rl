# Stage 0 (vi): CompatGymEnv tables vs 42404f6, entry for entry (PROTOTYPE)

9 Nov 2026, Opus 5.5 helper (brief `../helper_brief_vi.md`); saved by the coordinator (the helper's harness refuses
report writes). A prototype measurement, not a passed gate: the Stage 1 table gate passes only through Stage 1's tests.
42404f6 in `py-42404f6` with the frozen checkout's `make_base_env`; 0.2.3 in `py-rust023`; walk seeds 700101-700143 only;
one process, one core. Rust citations from release commit cb8bb1b (`mask.rs`, `action.rs` unchanged to HEAD).

## Result

With the plan's edits (a)-(d) the prototype equals 42404f6 on every transferred state (every entry, the mask vector, and
the numpy generator state after each call), with two exceptions:
1. **Aura** (allowed difference 2): 404 builds; with edit (c) off, all 404 are equal, generator state included.
2. **SellJoker / SellConsumable at round eval**: 0.2.3 offers them, 42404f6 did not (6 states = 24 builds; the first
   table difference in 37 of 172 native runs). Explained rule-fix mask change, not yet admitted (open item 1).

`consumable_target_info` equals 42404f6's `get_consumable_target_info` on 1,347/1,347. No class (i) (compat measure
wrong) and no class (iv) (unknown) finding.

## The prototype (`compat_env.py`, Rust venv; plan section 4)

- `PyAdapter` wraps `DirectAdapter` by composition and forwards `reset`, `step`, `get_legal_actions`, `game`, `done`,
  `won`; upstream takes the Python-table path (`env._core is None` asserted). `CompatGymEnv(max_free_moves=None,
  on_refusal="raise")`.
- `_enumerate_actions`: full copy of upstream `gymnasium_wrapper.py:512-571` with (a) types 21, 22 skipped; (b) types
  15-20 from 42404f6's legality (`action_space.py` `get_action_mask`); (c) Aura expanded in place, one `(t, e, (i,))` per
  editionless hand card; (d) 42404f6's numpy `_subsample` (`rng.choice`, sorted) on `default_rng()` at construction,
  `default_rng(seed)` at a seeded reset.
- The copy carries `_card_combos`, `_cached_card_actions`, `_card_actions`, `_subsample`, `CARD_COMBO_BUDGET`;
  `install_full_card_table` (Bell filter off) and `set_combo_budget` patch the copy's globals; `set_action_space` rebinds
  `_jw.MAX_ACTIONS` and `_jw._MASK_TABLE` (exercised at 640).
- Nothing stubbed. Probe switches only: `AURA_EXPAND=False`; `VI_ROUND_EVAL_NO_SELL=1` (off by default).
- Not in the prototype (Stage 1): `RunWrapper` and its `StateCache`, executing Aura entries, `NotPortedError` counts,
  cap and refusal reachability.

Seeds: both envs map `reset(seed=s)` to table generator `default_rng(s)` (42404f6 `gymnasium_wrapper.py:254`) and game
seed `str(s)` (`:258`; upstream `:347` -> `DirectAdapter.reset` -> `Game.new`); upstream's `Xoshiro256(s)` has no
reader. Evidence: at budget 200 the first hand's 218 combos subsample to equal tables.

## Commands (from `stage0/vi/`, `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 taskset -c 3`)

```
~/.cache/jdvenvs/py-42404f6/bin/python export_py.py out/cases.jsonl.gz                            # 17 s, 2,208 cases
~/.cache/jdvenvs/py-rust023/bin/python compare_rs.py out/cases.jsonl.gz out/compare_result.json   # 10 s
~/.cache/jdvenvs/py-42404f6/bin/python native_py.py out/native.jsonl.gz                           # 96 s, 172 runs
~/.cache/jdvenvs/py-rust023/bin/python native_rs.py out/native.jsonl.gz out/native_result.json    # 12 s
VI_ROUND_EVAL_NO_SELL=1 (the two Rust commands) -> out/*_noresell.json
~/.cache/jdvenvs/py-rust023/bin/python probe_700131.py 39
```

## Transferred states

Cases: walk tapes replayed from `reset(seed)` with `py_step`; `conv(gs_t)` checked against the stored snap (no drift
over 763 states); edited states are copies with the global sort-id counter restored. Four configs per state (budget 218
or 200 x 500 or 640 slots), each with `default_rng(K)`, K from (seed, t, case). Rust: `Game.from_dict(conv(S))` (0
failures), mask as `BalatroEnvironment` builds it (`env_view("vanilla", True)`), the prototype's `_enumerate_actions`.
Compared: every entry (type, entity, card target, order), the MaskablePPO mask, the generator state after the call, and
the mask parts the copy reads (`card_mask`, `forced_card`, min/max select, type and entity masks 0-14). 43 game_over
states left out (both tables empty).

Coverage: all 720 non-terminal walk states (409 hand play: 385 with 8 cards, 21 with 7, 3 with 11; 127 shop; 107 blind
select; 41 round eval; 36 pack: 13 Arcana with a dealt hand, 12 Buffoon, 5 Standard, 5 Celestial); hands of 9, 10, 11,
12 cards (Juggler, Troubadour, Turtle Bean; 86 each; 12 cards = 1,585 combos, over `_CACHE_MAX_COMBOS`, the
sample-first branch); a 12-card hand holding The Star and The Moon (4 x 218 entries, past 640), with and without Bell;
tables at the slot count (273 at 218/500, 258 at 218/640, 270 at 200/500, 172 at 200/640, every non-Aura one equal);
Cerulean Bell on 8, 10, 12-card hands (258 states, `forced_card` and `card_mask` equal); every one of 52 Tarot,
Spectral and Planet keys held alone in 3 hand-play, 3 shop, 3 blind-select states (459); Aura held with an editioned
first card, with The Magician on a 10-card hand, with The Star on a 12-card hand; all 40 Tarot and Spectral keys as the
pack card in 3 Arcana states, and again relabelled Spectral (240).

| Phase | Cases | States | Equal per config |
|---|---|---|---|
| blind_select | walk / held consumable / Aura held | 107 / 153 / 3 | 107 / 153 / 3 |
| selecting_hand | walk | 409 | 409 |
| selecting_hand | hands 9 / 10 / 11 / 12 | 86 each | all |
| selecting_hand | 12 + Star + Moon; Bell 8 / 10 / 12 + Star + Moon | 86 each | all |
| selecting_hand | held consumable (no Aura) | 153 | 153 |
| selecting_hand | Aura held (4 variants) | 95 | 0 (Aura class) |
| round_eval | walk | 41 | 35 (6 differ by sells) |
| shop | walk / held / Aura | 127 / 153 / 3 | all |
| pack_opening | walk / Arcana card / Spectral card | 36 / 117 / 117 | all |
| pack_opening | Aura as pack card | 6 | 0 (Aura class) |
| **total** | | **2,208** | **2,101** |

8,832 builds (629,446 / 666,151 / 591,547 / 627,259 entries per config): 8,404 equal, 404 Aura, 24 round-eval sells.

Where the raw Rust mask differs and edits (a)/(b) restore 42404f6's table: types 21/22 set in 17 shop states (a); hand
swaps 17/18 in 253 pack states with a dealt hand (b; G206, `mask.rs:237`); joker swaps 15/16 in 4 blind-select, 1
round-eval, 2 pack states (b; G206, `mask.rs:169, 197, 238`).

`consumable_target_info`: 1,347 equal (353 needs targets, 994 none). Aura gives `(0, 0, False)` on both engines (its
config has no `max_highlighted`, `jackdaw-env/src/action.rs:260-275`), so edit (c) inserts entries.

## Native lockstep

43 seeds x 4 configs = 172 runs. 42404f6 policy: a fixed policy over non-idle entries (`Random("S0VI_<seed>_<cfg>")`
picks a type by weight then an entry; PlayHand = the frozen checkout's greedy play; Discard = the cards outside it); the
prototype replays the same indices; tables compared every step; states compared on the first 40 steps (`conv(S_t)` vs the
native Rust state, sort ids by rank, `walk_rs.py`'s ignore list); each run stops at its first table difference.

- 3,823 steps, 901,382 entries, no Rust step error. 135 runs equal to game over; 37 stop at round eval, where
  42404f6's table is `[CashOut]` and Rust also offers SellJoker (34) or SellConsumable (3).
- 142 runs show a state difference within 40 steps (first at t = 1-9: 135 round eval blind fields and targets, 5 pack
  opening, 2 `last_blind_was_boss`); the table was still equal at that step in all 142 (converter classes A, C, H, L).
- With the round-eval sells off: 171/172 equal to game over (4,713 steps, 1,076,814 entries). The one left, 700131 at
  218/640: a Standard pick (S_Q) at t=27 goes to deck position 0 on Rust and the end on 42404f6 (G38, class G); at t=40
  Rust is at game over, 42404f6 at round eval; on the transferred S_39 the same action takes Rust to round eval.

## Differences by class

| Class | What | Count | Example | Cause |
|---|---|---|---|---|
| (i) compat measure wrong | none | 0 | | |
| (ii) known game-state difference | deck order after a Standard pick | 1 native run (sells off) | 700131 218/640 | G38 |
| (iii) rule-fix mask change, not admitted | SellJoker / SellConsumable at round eval | 6 states (24 builds); 37 native runs | 700103 t=18: 42404f6 `[CashOut]`, Rust `[CashOut, SellJoker 0]` | 0.2.3 `crates/jackdaw-env/src/mask.rs:191-195`, G203, card.lua:1640-1653; 42404f6 `action_space.py:262-265` offers CashOut and consumables only |
| Aura (allowed) | Aura entry expanded | 404 builds: 57 exact (later indices shift by n - 1), 347 over the slot limit so the subsample draws differently | `held:c_aura`, 700101 t=1: 454 -> 461 entries | edit (c); with it off all 404 equal |
| (iv) unknown | none | 0 | | |

## Open items

1. **Round-eval sells**: (A) admit as a rule fix (source line and reproducer above), or (B) add compatibility edit (e)
   keeping 42404f6's round-eval legality for types 9 and 10 (the sells-off test shows nothing else then differs).
   For A: 42404f6's own comment says selling is allowed "everywhere except mid-scoring" (card.lua:1640) but its
   round-eval branch never offers it. Under A, CashOut stays at slot 0 but every UseConsumable entry at round eval shifts
   by the sell entries listed before it (type order 4, 9, 10, 11). Helper recommendation: B (tables equal, trained
   policies' indices keep their meaning). Coordinator: B, put to the council.
2. G206 idle moves are handled by edit (b) as the plan intended; the counts above are its measurement.
3. Coverage gaps for Stage 1: Spectral packs and cards only in edited states; no Buffoon or Celestial pack holding a
   targeted card; no Ante 8 state, Negative joker at full slots, or sticker eligibility.
4. Aura entries enumerated but not executed (Stage 1 Aura tests).
