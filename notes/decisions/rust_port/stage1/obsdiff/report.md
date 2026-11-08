# Stage 1 Q2: base observation, 42404f6 vs 0.2.3, field by field (PROTOTYPE)

9 Nov 2026, Opus 5.5 helper (brief `../helper_brief_obsdiff.md`); the helper's harness refused the report write, so the
coordinator saved this text (lightly condensed, numbers and lines kept). Prototype measurement, not a passed gate.
42404f6 in `py-42404f6` with the frozen checkout's `make_base_env`; 0.2.3 in `py-rust023` through the Stage 0 (vi)
prototype `CompatGymEnv` on the Python-table path (`stage0/vi/compat_env.py`, sha256 prefix `876bc7b802cdd386`); converter
`stage0/convert.py` (sha256 prefix `9674e4de6e6c36e4`). Walk seeds 700101-700143 only; one process, `taskset -c 5`. Lines:
`rs:` = `crates/jackdaw-env/src/observation.rs` at `v0.2.3`; `py:` = `jackdaw/env/observation.py` in `py-42404f6`.
Coordinator spot-check: `out/obs_result.json` cases 2,251, equal 2,251, no load failures.

**Base observation** = the dict `make_base_env()` returns: `global` (235), `hand_card` (8x15), `joker` (5x15),
`consumable` (2x7), `shop_item` (10x9), `pack_card` (5x15), `entity_counts` (5), float32. 42404f6: `encode_observation(gs)`
-> `to_game_observation()` -> `_build_obs`. 0.2.3: `env_view("vanilla", True)` -> `observation_from_buffer` ->
`to_game_observation()` -> `_build_obs` (checked equal to `Game.observation_buffer()` on 91 sampled states).

## Result

1. **Transferred states: 2,251/2,251 equal** on every key, shape, dtype and element (the 2,208 (vi) cases + 43 game_over
   walk states). No encoding difference. This tests the encoder only: the converter writes 42404f6's timing fields.
2. **Native lockstep: every difference is a known timing convention** (Stage 0 converter classes B, C, D, H, A); none an
   encoding difference, rule fix or unknown. All in `global` (16 of 235 columns seen), never an entity key or
   `entity_counts`, only outside a round.

| Run set | Steps | Equal | Differ | selecting_hand | game_over | blind_select | round_eval | shop | pack_opening |
|---|---|---|---|---|---|---|---|---|---|
| 5 runs, b218_a500, 700101-700105, 40 steps | 138 | 86 | 52 | 82/82 | 4/4 | 0/18 | 0/10 | 0/20 | 0/4 |
| all 43 seeds | 888 | 534 | 354 | 501/501 | 33/33 | 0/118 | 0/63 | 0/143 | 0/30 |

Under plan:327-336 these are outcome (ii): a timing convention is neither an admitted rule fix nor Aura, so the
compatibility encoder rebuilds them to 42404f6's values.

## Table (native lockstep, 43 seeds; examples 42404f6 first)

| Key[col] | Feature | States (5 / 43) | Example | rs / py | Cause | Class |
|---|---|---|---|---|---|---|
| global[13] | hands_left/10 | 22 / 291 | 700101 t=0 blind_select: 0 vs 0.4 | rs:684 / py:757 | H: Rust refills at cash out (shop.rs:44-52), 42404f6 at select (run_init.py:382-383); also the opening blind_select | H |
| global[14] | discards_left/10 | 20 / 245 | 700101 t=9 shop: 0.1 vs 0.4 | rs:685 / py:758 | H | H |
| global[18] | log blind chips | 44 / 302 | 700101 t=8 round_eval: 8.234 vs 0 | rs:679, 689 / py:750, 762 | B: Rust empties the blind at defeat (blind.rs:543-545); 42404f6 keeps it to the next select (game.py:179) | B |
| global[20] | chips / blind chips | 44 / 302 | 0.104 vs 1.0 | rs:691 / py:764 | B and C | B, C |
| global[124] | blind mult/4 | 44 / 302 | 0.25 vs 0 | rs:727 / py:806 | B | B |
| global[19] | log chips | 34 / 239 | 700101 t=9 shop: 8.290 vs 0 | rs:690 / py:763 | C: chips reset at cash out (shop.rs:33) vs at select (game.py:180) | C |
| global[7], [8], [9] | blind_on_deck one-hot | 20, 29, 13 / 151, 206, 73 | 700101 t=8: [7] 0 vs 1, [8] 1 vs 0 | rs:675 / py:743 | D: 42404f6 advances at round end (game.py:2191-2215), Rust at screen open (select.rs:41-52, 147-152) | D |
| global[122] | blind is boss | 4 / 33 | 700104 t=21 round_eval (bl_pillar beaten): 1 vs 0 | rs:725 / py:804 | B | B |
| global[125]-[128] | boss debuff suit | 0 / 5, 9, 6, 1 | 700136 t=24: [126] 1 vs 0 | rs:732 / py:811 | B | B |
| global[130] | round position Small | 3 / 28 | 700104 t=21: 1 vs 0 | rs:744 / py:822 | A: next ante's blind states at round end (game.py:2214) vs at cash out (shop.rs:34-40); also D | A, D |
| global[226] | score-to-blind ratio | 1 / 8 | 700103 t=8 pack_opening: 0.395 vs 0 | rs:796 / py:899 | B | B |

Same cause, not reached (so 16 is not a complete count): [6] `blind_on_deck` None (D); [123] blind disabled (B); [129]
face debuff (B); [131], [132] round position Big and Boss (A, D); [234] urgency (rs:854 / py:956; B, H). Column [26] is
hard-coded 0 in Rust (rs:699) and 0 for every blind in 42404f6 (py:770): equal everywhere.

Lockstep notes: runs stop at the first table difference (8 of 43 at round-eval SellJoker/SellConsumable, G203; 1 of the 5
briefed runs). 49 steps differ while `state_diff` reports the state equal: blind_select [13]/[14] (that diff ignores the
blind-select counters, class H). Other state differences in the same steps (P, T, deck order) reach no observation column.

## What a rebuild needs

Outside a round the 0.2.3 state no longer holds what 42404f6 encodes, so the rebuild is not a stateless re-encode:
- a per-episode **last-round record**, written at round end: blind chips, mult, boss, disabled, debuff suit/face; chips;
  hands_left, discards_left (0 and 0 before the first round);
- two derived rules: step `blind_on_deck` forward as 42404f6 does at round end (D); round position after a boss from the
  advanced ante (A).
Only `global`, only the four out-of-round phases; separate from `RunWrapper`'s per-step `StateCache`. Gate: the lockstep
shows 0 differing columns and the 2,251 transferred states stay equal.

## Recommendation for decision 2

**(A)**: build and gate it in Stage 1 (few, local differences; under (B) 354/888 native steps would go ungated until
Stage 2).

## Commands (from `obsdiff/`, `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 taskset -c 5`; tapes unzipped in `/tmp/jru/wb/`)

```
~/.cache/jdvenvs/py-42404f6/bin/python obs_py.py /tmp/jru/obsdiff/cases_obs.jsonl.gz                       # 13 s, 2,251 cases, drift 0
~/.cache/jdvenvs/py-rust023/bin/python obs_rs.py /tmp/jru/obsdiff/cases_obs.jsonl.gz /tmp/jru/obsdiff/obs_result.json   # 6 s
~/.cache/jdvenvs/py-42404f6/bin/python lock_py.py /tmp/jru/obsdiff/lock.jsonl.gz 700101 700105 40
~/.cache/jdvenvs/py-rust023/bin/python lock_rs.py /tmp/jru/obsdiff/lock.jsonl.gz /tmp/jru/obsdiff/lock5_result.json
~/.cache/jdvenvs/py-42404f6/bin/python lock_py.py /tmp/jru/obsdiff/lock43.jsonl.gz 700101 700143 40
~/.cache/jdvenvs/py-rust023/bin/python lock_rs.py /tmp/jru/obsdiff/lock43.jsonl.gz /tmp/jru/obsdiff/lock43_result.json
```

Scripts: `obs_py.py` (copy of `export_py.py` recording the observation), `obs_rs.py` (element-by-element comparer; caught a
planted one-element change on 91/91 sampled states), `lock_py.py` (copy of `native_py.py` also recording observations),
`lock_rs.py` (replays the actions on the prototype with `native_rs.py`'s `state_diff`). Small outputs in `out/`; large
dumps in `/tmp/jru/obsdiff/`. Not exercised: Ante 8 and win states, long play (40-step runs).
