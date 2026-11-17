# Stage 1 build, step 7 finish: harness changes 1-7, the [21] rule, the third tape set, T on three sets

9 Nov 2026, Opus 5.5 helper (brief `../helper_brief_build_7.md`). I made no commits and no installs, and started no
sub-agents. Linux ran on core 5 only (`taskset -c 5`, `OMP_NUM_THREADS=1`), one process at a time. The Mac ran 8
processes for the tape generation. Game seeds used: 710061-710090 (tapes3), plus the existing sets 710001-710060 and
the test fixtures. No panel or pilot seed was used. These are build results, not the stage gate.

## Result

- **All 143 T events are classified across the three sets** (P1 46, deep 53, tapes3 44). An event is a tape's first
  divergence or a later onset. Strict mode (`JRU_P1_STRICT=1`) passes on all three sets. The obs gate has 0
  unexplained differing columns, `not_ported` is 0, and no table differs on a gated step.
- **tapes3 found five new manifestations.** Each has Rust, 42404f6 and Lua lines and a transferred-state reproducer
  (below). Four are in classes the report already admits (G38, G50, G182, G13). One class is new to the report, G30.
  Upstream lists it as fixed. **No divergence is unclassified, so I have no owner question.**
- **tapes3 reaches Ante 6 at most (16 blinds beaten), not Ante 7-8.** Of the 120 tapes, 83 end in Ante 1. A policy
  that discards only when no play scores loses early more often. T coverage of Antes 7-8 stays at the fixtures.
- **A harness gap surfaced and is closed.** The replay did not handle the Aura expansion (edit (c)), so tapes3's
  710074 b200_a500 t=44 failed as a gated table difference. The replay now maps indices through the expansion. This
  also explains notes_23's P1 table difference (710021 b200_a640 t=47, 11 vs 18 entries): it is an exact Aura
  expansion, now mapped, and that tape replays to its end.

## Changes (classify report, proposed changes 1-7)

| # | Where | What |
|---|---|---|
| 1 | `tests/test_rs_support.py` `known_timing` | Conditional known timing. K/A6 pack and deck costs apply only on a card with a `front` (a playing card). G53 (`current_round.reroll_cost`, `round_resets.temp_reroll_cost`) applies only while Rust's `temp_reroll_cost` is set. I (`sim.pending_cashout`, `tags`) applies only at round_eval after a boss (42404f6's kept blind has `boss` true). Each rule carries its class and lines in a comment. |
| 2 | same | `round_resets.(blind_choices\|blind_tags)` and `sets.bosses_used` were dropped from the unconditional regex. They count as known timing only in class A's window (round_eval after a boss). Checked: across all three sets these paths appear in no phase outside the window (per-phase path counts in `p1_replay_*.json.gz`, `path_counts`). This replaces scan.py's HIDDEN check. I's `sim.pending_cashout` appears outside its window twice, both in tapes3 and both inside ungated stretches after real events. 710071 b200_a640 is at round_eval after the G182 payout (interest on different dollars). 710074 b200_a500 is at t=79, game_over vs round_eval after the G13 onset. |
| 3 | `tests/test_rs_allowlist.py` (new, data), strict check in `tests/test_rs_p1_replay.py` | `ALLOWLIST`: for each tape, its events in order: the first divergence plus every onset, meaning an ungated step after a gated one. Each event has `t`, the class signature `sig`, a `label` and `src` (`report` = hand-checked in the classify report: 62; `notes_7` = checked here: 81). `OBS_ALLOW` holds the G12-obs entry (710035 b218_a640 t=22, [123]). Strict mode compares events and obs exceptions with the allowlist in both directions, so a missing or a stale entry fails. Built by `make_allowlist.py` from `label_events.py`'s labels. |
| 4 | `test_rs_support.matched_diff` | scan.py's sort_id-rank card matching. Rust's `sim.pending_deck_bottom` is read as the deck bottom. Keys are a card field, `MOVE:a->b` or `ORDER:area`. `divergence()` now uses it. |
| 5 | `test_rs_p1_replay.replay` | Per-step gate. A step is gated when every differing path is `unread` (G13 discard debuff, G41, G42, G59) or `rule_obs` (G35 excuses [34], [39], [44]; G265 at game over excuses [15]; G182 excuses nothing), or when nothing differs. Gated steps check table, both masks, generator, phase, reward, flags, `run/*` and the observation. Reward, flags and `run/*` also need the previous step gated. Ungated steps are counted and reported. The gate restarts as soon as a step is gated again. |
| 6 | same | The state is compared before the table. Deep 710051 b200_a500 t=20 and b218_a500 t=29 (G37) are now first divergences; before, the table difference hid them. |
| 7 | `scripts/obs_compat.py` | The [21] rule (module docstring). In hand play, and at a game over reached from it, while Rust's `temp_reroll_cost` is set: [21] = (0 if `free_rerolls` > 0 else `round_resets.reroll_cost` + `reroll_cost_increase`) / 10. The fields are read with `Game.to_dict()` (1.3 ms) after a native SelectBlind and after a SellJoker in hand play, and cached for the round. `installed()` clears the cache, so the rule never fires on a transferred state. [34], [39], [44], [15] and [123] pass through (docstring). No rebuild code was added for them. |
| - | `test_rs_p1_replay.aura_map` | Aura steps. Where Rust's table is 42404f6's with each untargeted Aura entry expanded (the tables test's `aura_exact`), the masks are compared through the index map and the tape's index action is mapped. A 42404f6 action on the untargeted Aura would stop the tape (`aura_stop`); none occurred. |

Unchanged: `scripts/compat_env.py`, `scripts/balatro_wrappers.py`. sha256 (first 16): `obs_compat.py`
0589b587ac43bda3, `test_rs_p1_replay.py` 519b7c3f2917a30a, `test_rs_support.py` e82f3e5fdc47261c,
`test_rs_allowlist.py` 6e4de112a9fde4d3, `test_rs_harness.py` 2ea9a6e5446f788b, `tapes3/tapes3_py.py`
b35736678ffe6f6c.

## Tests: 87 passed (`py-rust023`, core 5, 143 s, `JRU_P1_STRICT=1`)

That is the previous 79 plus 8 new. Log: `out_7/suite_7.txt`.
- `test_rs_obs_compat.py`, 2 new [21] tests on a stand-in game. They cover the SelectBlind read, the cache, the
  re-read after a joker sale, the game over, out of round, Rust's temp null, and an installed state with no read.
  **Written first and seen failing.** After the edit the lockstep (1,054 steps, 0 differing) and the 2,251 transferred
  states are still equal.
- `test_rs_harness.py` (new, 6 tests): the known-timing conditions; sort_id matching (renumbered ids give {}, a swap
  gives `ORDER:deck`); the pending deck bottom; K on a pack's playing card; the class kinds; the strict check (a
  missing, a stale and a different-class entry, and an unused OBS_ALLOW entry all fail); every label is a documented
  class. **Written after the code.** I checked the controls by mutation instead: the old regex-only `known_timing`
  fails two tests, and ignoring `pending_deck_bottom` fails one.
- `test_rs_p1_replay.py`: the T test (above), strict on all three sets (`out_7/t_strict_runs.txt`).

## T tables (`out_7/t_tables.md`)

| | P1 | deep | tapes3 |
|---|---:|---:|---:|
| tapes / 42404f6 steps | 120 / 3222 | 120 / 3650 | 120 / 3233 |
| steps replayed / gated | 3342 / 3067 | 3710 / 3379 | 3175 / 2828 |
| tapes with a divergence / events | 40 / 46 | 44 / 53 | 32 / 44 |
| gated mismatches (mask, generator, reward, flags, run/*) | 0 | 0 | 0 |
| mismatches on ungated steps (reported) | 0 | rng_after:2 | flags, phase, reward, run_info: 1 each (710074 after its G13 onset) |
| obs: gated steps with an unexplained column | 0 | 0 | 0 |
| obs: gated steps with excused columns | 36 (G35, 710015) | 2 (G12-obs [123]; G265 [15]) | 0 |
| obs: ungated steps differing (reported) | 28 | 9 | 24 |
| table differences (none on a gated step) | 0 | 3 | 6 |
| Aura steps mapped / Aura stops | 1 / 0 | 0 / 0 | 1 / 0 |
| not_ported | 0 | 0 | 0 |
| strict problems | 0 | 0 | 0 |

P1 "steps replayed" includes each tape's terminal row (3,222 + 120). Deep and tapes3 stop at their table differences.

Events by label (one event can carry two labels):

| Label | P1 | deep | tapes3 |
|---|---:|---:|---:|
| G38 Standard pick | 15 | 13 | 19 |
| G50 suit tiebreak | 10 | 8 | 11 (2 via Death) |
| G57 The Hook | 8 | 16 | 0 |
| G182 To Do List hand / payout | 4 / 0 | 9 / 0 | 12 / 6 |
| G13 discard debuff / re-debuff on enhancement | 4 / 0 | 0 / 0 | 1 / 1 |
| G41 | 2 | 4 | 0 |
| G42 | 3 | 0 | 0 |
| G38 pack routing (+G60 Grim) | 3 (2) | 0 | 0 |
| G35, G59 | 1, 1 | 0 | 0 |
| G55, G37, G265 | 0 | 1, 2, 1 | 0 |
| G38 bought playing card | 0 | 0 | 1 |
| G30 Death copies the ability | 0 | 0 | 1 |

K/A6, G53 and I no longer appear as events: they are known timing now (change 1). Before, 25 first divergences
were K. On those tapes the first divergence moved to the next real event, almost always a G38 Standard pick on the
same pack (`ORDER:deck` after `PickPackCard` in a Standard pack). Those are among the `notes_7` entries. Every
`notes_7` label was checked against its paths and its 42404f6 context (action, blind, pack, picked or used card), as
printed in `out_7/events_*.md`. Only the new manifestations below have new reproducers.

## tapes3: depth distribution

| | tapes3 (710061-710090 x 4) |
|---|---|
| final ante (ante:tapes) | 1:83, 2:10, 3:16, 4:6, 5:4, 6:1 |
| blinds beaten (value:tapes) | 0:31, 1:34, 2:18, 3:2, 4:7, 5:1, 6:3, 7:3, 8:10, 11:6, 12:1, 13:3, 16:1 (median 1, max 16) |
| tape length median / max | 13.5 / 127 steps |
| first divergence by ante (ante:tapes) | 1:12, 2:10, 3:7, 4:2, 5:1 |
| first divergence step min / median / 90% / max | 6 / 20 / 50 / 89 |
| events by ante | 1:18, 2:11, 3:9, 4:3, 5:3 |
| tapes without a divergence | 88 |

## New manifestations in tapes3 (reproducers: `repro_7.py`, output `out_7/repro_7.txt`)

Left is 42404f6 and right is Rust, as in the classify report. Lua is 1.0.1o at `/tmp/balatro_src_1.0.1o/`; Rust is
tag v0.2.3.

| Class | Event | Rust v0.2.3 | 42404f6 | Lua 1.0.1o | Upstream | Reproducer (transferred state) | Read by |
|---|---|---|---|---|---|---|---|
| **G30** Death copies the source's whole ability (new to the report) | 710062 b218_a500 t=74 (Death; `played_this_ante` missing vs true on the target) | consumables.rs:382-400 (`card.ability = src.ability`); hand.rs:145-152 | game.py:2603-2618 (base, edition, seal, center only) | common_events.lua:2156-2167 (copy_card copies every ability key); card.lua:1111-1119 | G30 (fixed) | `G30_death_ability`: target `played_this_ante` missing vs true; tiebreak 0.004 vs 0.003 | The Pillar (blind.lua:634; 42404f6 blind.py:171): only within the ante. Not reached here |
| G50 via Death | 710069 b200_a500 t=35; the G50 part of the 710062 event | `copy_card_onto` -> `set_card_base` (card.rs:228-244) | game.py:2603-2618 -> `set_base` | copy_card -> `set_base` (common_events.lua:2160, card.lua:110) | G50 | `G50_death`: 0.002 vs 0.004 | hand-order ties (as G50) |
| G38 bought playing card | 710069 b200_a640 t=45 (BuyCard of a shop `c_base`) | area.rs:866-880 (a deck takes new cards at index 0) | game.py:1266 (`deck.append`, top) | button_callbacks.lua:2427 `G.deck:emplace` -> cardarea.lua:33-34 | G38 ("bought playing cards, Standard pack picks") | `G38_bought`: C_3 at the deck top vs bottom | the next deal before a shuffle |
| G182 payout | 6 onsets: 710061 x2, 710071 x4 (`game.dollars` +4, `last_score.dollars` 4) | as G182 | as G182 | card.lua:2977-2984 | G182 | `G182_payout_downstream`: from the converted state (42404f6's hand) both engines pay the same, so the $4 comes from the To Do List hand alone. The labeller checks that the played hand is Rust's To Do hand (from 42404f6's `hands.*.played`) and that the difference is +4 | dollars, then the shop (tables differ later on ungated steps) |
| G13 re-debuff on an enhancement change | 710074 b200_a500 t=77 (The Magician under The Pillar: hand cards debuffed true vs false) | pools.rs:345-351 (`set_card_ability` -> `debuff_card`) | game.py:2585-2588 (`set_ability`, no re-check) | card.lua:275 (fresh ability table, so `played_this_ante` is gone) and :365 (`if not initial then G.GAME.blind:debuff_card(self)`) | G13 ("not re-checked after a suit/rank/enhancement change") | `G13_magician_pillar`: Lucky cards debuffed vs not | scoring: debuffed cards do not score. This one is read: at t=78 the score is 2,538 vs 2,808, and at t=79 42404f6 loses the Ante 4 boss while Rust beats it (game_over vs round_eval) |

## Checks the advisor named

All hold. Deep 710051's G37 events are first divergences at t=20 and t=29. 710035 b218_a640 t=22 is gated, and [123]
is its only differing column (OBS_ALLOW). 710008 x2 and deep 710047 b218_a500 have no [21] difference (rule on; the
RR fields are known timing). 710021 b200_a640: the G38 onset at t=46 is ungated, and t=47 is an Aura step. Class A
paths appear nowhere outside the window.

## tapes3 data

`tapes3/tapes3_py.py`, a copy of `classify/tapes_deep_py.py`. The policy is read literally from the coordinator's
decision. Type 9 (SellJoker) and type 3 (SkipBlind) are always dropped. Type 1 (Discard) is dropped unless the frozen
`best_play` over all combinations scores <= 0. The cheapest-joker buy stays. Everything else is native_py. The
generator is `S7V_<seed>_<cfg>`. Fallback (no candidate left) was counted: 0. Mac: `tapes3/mac_tapes3.sh`, 8
processes, 18 s. Tapes are in `/tmp/jru/stage1_testdata/tapes3/` on both machines (240 files, 13 MB). The Mac and
Linux copies are equal (240 sha256). Seeds 710061, 710075 and 710090 were regenerated on Linux: 24/24 files
byte-identical. Manifest: `tapes3/manifest.tsv` (sha256, seed, config, steps, end, ante, blinds, fallback).

## Open issues

1. **Antes 7-8 are not covered by T.** tapes3 reaches Ante 6 at most. A deeper tape set would need a stronger
   policy, for example a scripted shop.
2. **Onsets are seen only at ungated-after-gated transitions.** A new class that first appears inside an ungated
   stretch (while a G50, G38 or G57 difference persists) is not an event. It shows only in the per-phase path counts.
   The per-step obs and mask gates do not run there either.
3. **G182 is `rule_obs` (gated).** Its payout shows up as an ungated `dollars` onset, labelled G182_todo_payout. The
   onset is accepted only when the played hand is Rust's To Do hand and the difference is $4.
4. **Rank matching after a lost or created card is noisy.** Each side is ranked on its own, so the diff cascades. It
   is never empty and never gated (tested).
5. **`label_events.py` labels are heuristic.** Each one is backed by the printed paths and context. Of the 81
   `notes_7` entries, only the new manifestations have new reproducers. The rest rely on the report's reproducers
   for their class (G38_pick, N_world, W_hook, O_todo, ...).
6. Classify report item 8 still applies to the Stage 2 converter: class B and C mappings outside a round, and
   `shop_free`.
7. The [21] rule adds one `Game.to_dict()` per round (1.3 ms) and one per SellJoker in hand play.
8. **Correction to notes_23 and the classify report.** The P1 table difference at 710021 b200_a640 t=47 (11 vs 18
   entries) is an exact Aura expansion, not a G38 consequence. The game-state event before it, a G38 Standard pick
   at t=46, is real and stays classified.

## Disclosures

- The [21] tests failed first with an AttributeError (the new constants did not exist yet), not with an assertion.
- The harness tests were written after the code. Their controls were checked by mutation (above).
- `src: "report"` was checked against the report's labels: all 62 `report` entries carry the same class as the
  report's hand-checked first divergence (names normalised).
- Small utilities ran as plain `python3` without `taskset`, each for a few seconds and never alongside a test run:
  `label_events.py`, `make_allowlist.py`, `t_tables.py`, the manifest script.
- Scratch on Linux: `/tmp/jru/s7f/` (run outputs), `/tmp/jru/t3try/`, `/tmp/jru/t3lin/`, `/tmp/jru/mac_tapes3.sh`.
  On the Mac: `~/jru/tapes3/` (logs), and `scripts`, `tests` and `notes/decisions/rust_port` rsynced to `~/jru/port/`.

## Commands

```
R=~/.cache/jdvenvs/py-rust023/bin/python; P=~/.cache/jdvenvs/py-42404f6/bin/python; T=/tmp/jru/stage1_testdata
# Mac: rsync scripts tests notes/decisions/rust_port to ~/jru/port, then
ssh mac 'cd ~/jru/port/notes/decisions/rust_port/stage1/tapes3 && nohup ./mac_tapes3.sh > ~/jru/tapes3/run.txt 2>&1 &'
# Linux, core 5, one process
$P -I tapes3/tapes3_py.py /tmp/jru/t3lin 710061 710061     # likewise 710075, 710090; cmp against $T/tapes3
JRU_P1_STRICT=1 JRU_TAPES=$T/tapes  JRU_OUT=/tmp/jru/s7f/p1     $R -m pytest -q tests/test_rs_p1_replay.py
JRU_P1_STRICT=1 JRU_TAPES=$T/deep_tapes JRU_OUT=/tmp/jru/s7f/deep $R -m pytest -q tests/test_rs_p1_replay.py
JRU_P1_STRICT=1 JRU_TAPES=$T/tapes3 JRU_OUT=/tmp/jru/s7f/tapes3 $R -m pytest -q tests/test_rs_p1_replay.py
python3 build/label_events.py /tmp/jru/s7f/lab_t3 /tmp/jru/s7f/tapes3/p1_replay.json:$T/tapes3     # 0 UNEXPLAINED
python3 build/make_allowlist.py /tmp/jru/s7f/lab_p1d.json /tmp/jru/s7f/lab_t3.json                 # ALLOWLIST body
$P -I build/repro_7.py $T/tapes3 all; $R -I build/repro_7.py $T/tapes3 all
python3 build/t_tables.py P1:...:$T/tapes deep:...:$T/deep_tapes tapes3:...:$T/tapes3
JRU_P1_STRICT=1 $R -m pytest -q tests/test_rs_*.py tests/test_fast_enumeration.py                 # 87 passed
```

Files: `build/label_events.py`, `make_allowlist.py`, `repro_7.py`, `t_tables.py`; `build/out_7/` (suite log, strict
runs, T tables, `p1_replay_{p1,deep,tapes3}.json.gz`, `events_*.md`, `repro_7.txt`); `tapes3/` (script, Mac
runner, manifest).
