# Stage 1 step 1: test data from non-panel walks (42404f6 side)

9 Nov 2026, Opus 5.5 helper (brief `../helper_brief_testdata.md`). No sub-agents, no commits. These files are test
data for Stage 1 steps 2-7. They are not a gate result.

## Result

| Acceptance check | Result |
|---|---|
| Every transferred state and fixture loads with Rust 0.2.3 `Game.from_dict` | **13,202 loaded, 0 failed** (9,844 cases: 9,035 with a snapshot and 809 walk cases read from their tapes; 16 fixtures; 3,342 P1 tape rows). Rust's re-export (`to_dict`) equals the loaded snapshot on all 13,202 |
| Converter no-drift (`conv(gs_t)` equals the stored snapshot on replay) | P1 tapes: 839 rows, **0 drift**, sort ids included. Stage 0 tapes: 763 rows, **0 drift** with sort ids compared by rank. 495 rows differ in absolute `sort_id` only, as Stage 0 recorded (`stage0/vi/export_py.py` comment). The check applies only to replayed tape states. Injected states have no stored snapshot, so their converter check is the Rust load and re-export equality (0 failures, 0 differ) |
| Seed check against the panel and pilot ranges | `check_seeds.py`: 296 files, 74 distinct game seeds (700101-700143, 710001-710031), **0 violations**. Every record seed and every snapshot's `rng.seed` and `run.seed` were checked. Negative control: a file with seed 100005 gives exit status 1 |
| Cross-check, Mac against Linux (1 core, `taskset -c 4`), seeds 710001-710005 | **Byte-identical**: 40/40 tape files (20 P1 tapes, 20 walk sidecars), the 5-seed case file (1,351 cases) and the fixture file. Both the gzip bytes and the decompressed content are equal (`out/xcheck_*.txt`) |
| `stage0/convert.py` pin | sha256 `9674e4de6e6c36e42afcf3dff592e1bda7c188ebb063608063ee9315c90d4a94` (equal on both machines) |
| Stage 0 case set regenerated with the unchanged `stage0/vi/export_py.py` (Mac) | 2,208 cases, drift 0. The content is equal to Stage 0's Linux `/tmp/jru/vi_out/cases.jsonl.gz` (sha256 of the decompressed content `631c1070...` on both). This set is not in the 13,202 above: its Rust side is Stage 0's `compare_rs.py` |

Coverage limit, for the coordinator: the brief's policy (the `vi/native_py.py` policy) loses early. All 120 P1 runs
end at game over by Ante 3: 3,222 agent steps, 5-67 per run, at most 5 blinds beaten. No run reaches the base env's
600-step truncation. 26 of the 30 `b218_a500` runs reach a shop. So the P1 tapes test jokers, shops and late antes only
lightly. The injected families below cover those states for the table gate, but not for T's lockstep. If step 7 needs
deeper tapes, it needs a different policy or more seeds. That choice belongs to the coordinator. The tapes follow the
brief.

## What was built (all in this folder)

| File | What |
|---|---|
| `tapes_py.py` | 1.1. P1 tapes on 42404f6 through the frozen `make_base_env` + `RunWrapper` |
| `common.py` | shared helpers: paths, seed guard, deterministic gzip, the (vi) table builder, state injections |
| `cases_py.py` | 1.2. the case builder (Stage 0 (vi) format) on the P1 sidecars and the Stage 0 tapes, plus the gap families |
| `fixtures_py.py` | 1.3. the hand-built fixtures |
| `load_rs.py` | Rust side (`py-rust023`): `Game.from_dict` on everything, re-export check |
| `check_seeds.py` | the seed check (exit status 1 on a violation) |
| `manifest.tsv` | every data file on Linux `/tmp/jru/stage1_testdata/`: bytes, sha256 of the file and of the decompressed content, line count |
| `out/` | the fixtures (`fixtures.jsonl.gz`, 92 KB), case-builder summaries, `load_rs.json`, cross-check lists, Mac logs (`mac_*.txt`) |

Data: Mac `~/jru/stage1_testdata/{tapes,cases}` (57 MB). Copied to Linux `/tmp/jru/stage1_testdata/{tapes,cases}`.
The Linux cross-check run is in `/tmp/jru/stage1_testdata/linux/`.

## 1.1 P1 tapes

Seeds 710001-710030. Configs `b218_a500`, `b218_a640`, `b200_a500`, `b200_a640`.
`RunWrapper(make_base_env(full_combos, actions))` with every other argument at the frozen defaults (`max_steps=600`,
`seed_prefix="TRAIN"`, no reward shaping; `RunWrapper` defaults). Then `reset(seed=s)`.

Policy: `random.Random("S1T_<seed>_<cfg>")` and the type weights from `vi/native_py.py`. A chosen PlayHand takes the
frozen greedy play (`baselines.best_play`). A chosen Discard takes the first five cards outside that play, when the mask
allows the entry. **One change from `native_py.py`:** the draw is over the entries `RunWrapper.action_masks()` allows
(idle masked, Bell filter applied), not over the raw non-idle table. `native_py.py` could draw a Bell combo without the
forced card and end the run with a step error.

`card.reset_sort_id_counter()` runs before each reset, so the absolute sort ids in the snapshots do not depend on how the
seeds are split across processes.

Each step writes one line to `p1_<seed>_<cfg>.jsonl.gz`. A header line comes first, the reset row is `t=0`, and a summary
line comes last. Each step line holds:
- `obs`: every observation key, flattened;
- `mask`: the `RunWrapper` mask, packed bits in hex; `base_mask`: the base env's mask;
- `table`: `[type, entity, cards]` per entry;
- `reward`, `terminated` and `truncated` from the step that led here;
- `run_info`: the `run/*` keys; `info_keys`: all info keys;
- `action`: the chosen index;
- `rng_before` and `rng_after`: the full PCG64 state of the table generator (`state`, `inc`, `has_uint32`, `uinteger`).

Sidecar `w<seed>_<cfg>.jsonl.gz`, in the Stage 0 walk format: `{t, action: engine action, snap: convert(state
before)}`, then a final `{action: null}` line.

| Config | Runs | Steps | Blinds beaten (runs) | Final ante (runs) |
|---|---:|---:|---|---|
| b218_a500 | 30 | 809 | 0:4, 1:7, 2:12, 3:4, 4:2, 5:1 | 1:20, 2:10 |
| b218_a640 | 30 | 903 | 0:1, 1:6, 2:14, 3:7, 4:2 | 1:19, 2:11 |
| b200_a500 | 30 | 742 | 0:5, 1:8, 2:10, 3:2, 4:5 | 1:19, 2:11 |
| b200_a640 | 30 | 768 | 0:4, 1:10, 2:10, 3:1, 4:4, 5:1 | 1:21, 2:8, 3:1 |

Every run ends `terminated` (game over). Wall time on the Mac: 5.4-6.4 s per shard, 8 shards.

## 1.2 Transferred-state cases

`cases_py.py` replays each walk-format tape from `reset(seed)` with `py_step`. It runs the no-drift check on every row,
then emits cases in the (vi) record format, with 42404f6's table under all four configs.

Changes from `export_py.py`:
- Ids are `"<seed>:<n>"` with a per-seed counter, and `K = (seed*100000 + t*100 + n%100)*4 + config index`. Any seed
  split gives the same rows.
- The (vi) sweeps are limited per seed: 2 hand-play states for the hand-size and Bell families, and 1 state per phase
  for the held-consumable and pack-card sweeps. `export_py.py` used 3 states per phase over the whole run.

The 30 new runs are the `b218_a500` run of each seed (the training default). The 43 Stage 0 tapes get the gap families
only. Their (vi) case set is the unchanged `export_py.py` rerun (2,208 cases, see Result).

| Source | Cases | Rows replayed | Drift (rank / strict) | Injection errors | Converter errors |
|---|---:|---:|---|---:|---:|
| P1, 30 seeds (6 files) | 8,153 | 839 | 0 / 0 | 0 | 0 |
| Stage 0 tapes, 43 seeds, gap families (2 files) | 1,691 | 763 | 0 / 495 (sort ids only) | 0 | 0 |
| Stage 0 tapes, unchanged `export_py.py` | 2,208 | 763 | 0 | | |

Counts per family, P1 + Stage 0 tapes. Each gap family runs on the first state of its phase in each seed, so a family
reaches only the seeds that reach that phase. 52 of the 73 seeds reach a shop.

| Family | Phase | Cases | How it is made |
|---|---|---:|---|
| walk (P1) | all | 809 (103 blind select, 450 hand, 56 round eval, 167 shop, 33 pack) | the replayed state |
| (vi) hand 9 / 10 / 11 / 12, 12 + Star + Moon | hand | 60 each | as `export_py.py` |
| (vi) Bell 8 / 10 / 12 | hand | 60 each | as `export_py.py` (relabelled blind) |
| (vi) held consumable, 52 keys | blind select / hand / shop | 1,560 / 1,680 / 1,352 | as `export_py.py` |
| (vi) pack card, Arcana / relabelled Spectral | pack | 440 / 440 | as `export_py.py` |
| **real Spectral pack** (normal / jumbo / mega by seed) | pack | 52 | booster put in shop slot 0, `py_step(OpenBooster)`. The engine generates the contents and deals the hand |
| **Aura as pack card in a real Arcana / Spectral pack**: plain, every dealt card editioned, first card editioned, 9 / 10 / 11 / 12 dealt cards | pack | 52 x 7 for each pack kind | the real pack, `pack_cards[0]` replaced by Aura |
| **Buffoon / Celestial pack with a targeted consumable held** (`TARGETED[seed % 40]`, and Aura) | pack | 104 / 104 | the consumable held, then `py_step(OpenBooster)`. The pack has no dealt hand |
| **Negative joker for sale at full joker slots**; controls: a plain joker at full slots, a Negative joker with a free slot | shop | 52 each | slots filled with Jokers (`add_to_deck`), shop slot 0 replaced. 42404f6 offers BuyCard for slot 0 with the Negative joker at full slots (52/52 states, all 4 configs) and never for the plain joker |
| **Stickers held**: Eternal, Perishable, Rental, Eternal + Rental | blind select / hand / shop / round eval | 73 / 73 / 52 / 52 | 42404f6 offers SellJoker for the Perishable and Rental jokers only |
| **Stickers for sale** (Eternal / Perishable / Rental joker in the shop) | shop | 156 | |
| **Aura held**: every hand card editioned; 9 / 10 / 11 / 12 cards | hand | 73 x 5 | |
| **Ante 8 blind select, Small up** | blind select | 73 | |
| **Ante 8 blind select, Boss up**, each of the 5 showdown bosses | blind select | 365 | `round_resets` moved to Ante 8, `blind_choices.Boss` set |
| **Ante 8 boss, hand play** | hand | 365 | `py_step(SelectBlind)`: the engine applies the boss (for example the Bell's forced card is set by the engine) |
| **Round eval after the Ante 8 boss** | round eval | 365 | blind chips set to 1, greedy play: `won` True, ante 9 on 42404f6 (all 365) |

## 1.3 Hand-built fixtures (`out/fixtures.jsonl.gz`, 16)

Every fixture has `snap` (the state before), `table` (42404f6, four configs), `actions` (an engine tape) and
`py_result` (what 42404f6 did). The base state is the first blind select of P1 seed 710002 (`b218_a500` sidecar, t=0).

| Fixture | 42404f6 result |
|---|---|
| `bell_8`, `bell_10`, `bell_12` (real Bell: Ante 8 `bl_final_bell` through SelectBlind; 10 and 12 cards from Troubadour / Juggler / Turtle Bean) | forced card 2; unfiltered table at b218/500 has 436 card entries, of which 198 (99 plays + 99 discards) / 183 / 167 contain the forced card |
| `ante8_win_<boss>` x 5 (1 hand left, target 1) | round eval, `won` True, ante 9, `blind_on_deck` Small |
| `ante8_loss` (target 10^12), `ante8_loss_low_target` (10^5, the `stage0/viii` variant) | game over, `won` False, ante 8 |
| `sixth_sense_bl_club`, `_bl_pillar` (six marked `played_this_ante`), `_bl_final_leaf`: the six of clubs debuffed, played alone as the round's first hand | the six is not destroyed, no Spectral is made (`engine/scoring.py:931-933`, `if sc.debuff: continue`) |
| `sixth_sense_no_boss_control` (the six not debuffed, Small blind) | the six is destroyed, a Spectral (`c_grim`) is made |
| `cap_tape`: base env `make_base_env()` (b218/500), seed 710031: SelectBlind, 12 idle moves in a row (sort rank, sort suit, swap left, swap right, x 3), PlayHand; table and index per step | 14/14 steps accepted, no truncation |
| `refusal_bell_unfiltered`: `bell_8` with PlayHand [0, 1] (no forced card) | engine: `IllegalActionError: Forced card (Cerulean Bell) must be in the selection`. Base env (seed 710032, the state installed and the table rebuilt; index 8 at b218/500): the same `jackdaw.engine.game.IllegalActionError` out of `step`; state unchanged |

## Gaps 42404f6 cannot reach

- **A targeted card as a Buffoon or Celestial pack card** (Q-R6 reading 2). Buffoon packs draw only from the Joker pool
  (`engine/packs.py:198-200`, `create_card("Joker", ...)`). Celestial packs draw from the Planet pool, where `soulable`
  can add Black Hole (`packs.py:164-188`). `get_consumable_target_info` gives `(0, 0, False)` for every Planet and for
  Black Hole (probe), so no Celestial pack card has a target. Reading 1 (a held targeted consumable while the pack is
  open) is covered: 208 cases.
- **Non-showdown bosses at Ante 8.** At `ante % win_ante == 0` the boss pool holds only the `showdown` bosses
  (`engine/blind.py:537-569`), so "each boss" at Ante 8 means the 5 finishers (`bl_final_acorn`, `_bell`, `_heart`,
  `_leaf`, `_vessel`).
- **Not built:** Eternal and Perishable on the same joker. Vanilla does not deal them together. This was not checked in
  the 42404f6 source, so it is a scope choice, not a finding.

## Commands

Linux (`notes/decisions/rust_port/stage1/testdata/`, `OMP_NUM_THREADS=1`, `taskset -c 4`):
```
~/.cache/jdvenvs/py-42404f6/bin/python -I tapes_py.py   /tmp/jru/stage1_testdata/linux/tapes 710001 710005
~/.cache/jdvenvs/py-42404f6/bin/python -I cases_py.py   /tmp/jru/stage1_testdata/linux/cases/p1_710001_710005.jsonl.gz p1 710001 710005 /tmp/jru/stage1_testdata/linux/tapes
~/.cache/jdvenvs/py-42404f6/bin/python -I fixtures_py.py /tmp/jru/stage1_testdata/linux/cases/fixtures.jsonl.gz 710002 /tmp/jru/stage1_testdata/linux/tapes
~/.cache/jdvenvs/py-42404f6/bin/python -I check_seeds.py /tmp/jru/stage1_testdata                    # 12 s
```
The Linux run took 21 s for all three. The Mac runs `../../mac_jobs/02/run_tapes.sh` and `run_cases.sh` (8 processes).
Wall times: cases 8.7-9.7 s per shard; `export_py.py` 16.5 s; fixtures 0.6 s; `load_rs.py` 48.7 s. The Rust load check:
```
~/.cache/jdvenvs/py-rust023/bin/python -I load_rs.py cases/load_rs.json --cases cases/p1_*.jsonl.gz cases/s0gap_*.jsonl.gz --fixtures cases/fixtures.jsonl.gz --tapes tapes
```
Script sha256 (the Mac copy equals Linux for every script that ran there): `tapes_py.py` 41859c87..., `common.py`
9ebd98db..., `cases_py.py` c804a24c..., `fixtures_py.py` 095c671f..., `load_rs.py` 0b8aab30..., `check_seeds.py`
185cd8f9... (Linux only), `stage0/vi/export_py.py` 762e668f...

## Notes for steps 2-7

- Walk cases have no `snap`. Read it from `tape` at row `t`, as `load_rs.py` does.
- The P1 tapes record the `RunWrapper` mask and the base mask separately. T1-T6 compare the base table and mask. M1/M2
  use the `RunWrapper` mask.
- Seeds used: P1 710001-710030; cap tape 710031; refusal env 710032. Fixtures derive from 710002's state.
- `.gitignore` hides `*.log` and `logs/`, so every log here is named `.txt`.
