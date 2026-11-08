# Stage 1 step 7 PROTOTYPE: classification of the P1 first divergences, three investigations, deeper tapes

9 Nov 2026, Opus 5.5 helper (brief `../helper_brief_classify.md`). The harness refused the report write; the coordinator
saved this text, condensed: the per-tape tables are in `out/p1_rows.md` (P1, hand-corrected) and `out/summary.md`
(both sets); every class, investigation, count, proposal and decision is kept here. Linux 1 core (`taskset -c 6`), Mac 8
processes under `~/jru/s7deep/`. Seeds 710001-710060 only. **Value order: left 42404f6 (converted sidecar), right Rust**
(Stage 0's `conv_classes/report.md` used the opposite order).

Sources: Lua Balatro 1.0.1o at `/tmp/balatro_src_1.0.1o/` (not durable; cite version and lines); Rust tag `v0.2.3`;
42404f6 from `py-42404f6` (`direct_url.json` commit 42404f61); G-numbers from upstream `docs/parity/gaps.md` at e427a91
(copied to `out/upstream_gaps_md.txt`) and commit messages; none of the cited fix commits (a704f30, 62d215b, 2c14b40,
660a252, 52f1ba8, 1ff4712, 55d4b1a, fba36e5, 2a7a704, 99737e8, 3c835fc, 82e6c00, 5d88e87, 4578ed5) is an ancestor of
42404f6 (`git merge-base --is-ancestor`).

## Result

- **P1 set** (120 tapes, 3,333 steps): 42 first game-state divergences, **all classified, 0 unexplained**: 13 K/A6, 8 G57,
  5 G50 (one with G13), 3 G13, 3 G182, 3 G38 pack routing (2 with G60), 2 G41, 2 G42, 1 each G53, G35, G59.
- **Deeper set** (120 tapes, 3,710 steps, seeds 710031-710060, cheapest-joker shop policy): 46 first divergences, **all
  classified**: 13 G57, 12 K/A6, 9 G182, 5 G50, 3 G41, and new rule fixes G55 (1), G37 (2), G265 (1), each with a Lua
  line and a transferred-state reproducer.
- **Observation-only finding the test cannot see** (deeper 710035 b218_a640 t=22): G12-obs, obs [123] for one step.
- **No case unexplained, so no owner question.**

## Method

`scan.py` replays each tape as `tests/test_rs_p1_replay.py` does and compares conv(S_t) with the live Rust state at every
walk state, but matches cards by sort_id rank, reads Rust's `sim.pending_deck_bottom` as the deck bottom, and keeps
comparing after the first divergence. `attribute()` labels path classes heuristically; every first-divergence label was
checked by hand with `probe.py`. HIDDEN check: `round_resets.blind_choices`, `blind_tags`, `sets.bosses_used` compared at
blind select and in hand play: none differ in either set. `obs_after.py`: observation columns after a divergence.
`replay_checks.py`: the test's own `replay()` on the deeper tapes.

## Classes

Reproducer = a `repro_p1.py` case (conv(S_t) into Rust via `Game.from_dict`; 42404f6 replayed to t with the no-drift
check; one action on both). Output: `out/repro_p1.txt`, `out/repro_deep.txt`.

| Class | Verdict | Rust v0.2.3 | 42404f6 | Lua 1.0.1o | Upstream | Reproducer | Readers, consequence |
|---|---|---|---|---|---|---|---|
| K/A6 pack-card costs | CONVENTION, unread (Stage 0 K, G122) | card.rs:848-874 | packs.py:242 (no `set_cost`) | card.lua:369-385 | G122 | `K_costs`: 0/0 vs 1/1, Foil H_K 6/3 | `sell_cost` read only for jokers/consumables (shop.rs:344, batch_d.rs:129, cards.rs:311-314; card.lua:1608, 2572, 4171, 4244); `cost` only in shop areas (legal.rs:153-180, action.rs:449-511); obs equal at all 13 K steps |
| G50 suit tiebreak kept across `set_base` | RULE FIX (Stage 0 N) | card.rs:228-244 | card.py:346 -> 209-212, 129 | card.lua:110, 138-141 | 82e6c00 | `N_world` | hand-order ties (`get_nominal`, card.lua:954); downstream index actions pick the other same-face card (710029 b218_a640 t=22-23) |
| G57 The Hook discards in hand order | RULE FIX (Stage 0 W) | blind.rs:359-376, flow.rs:52-58 | game.py:3320-3337 | blind.lua:466-482; state_events.lua:392 | 52f1ba8 | `W_hook` | discard order only; the next shuffle erases it (misc_functions.lua:209-211); every G57 tape reconverges by the next shop or ends |
| G38 Standard pick to the deck bottom | RULE FIX (Stage 0 G) | area.rs:866-880 | game.py:1729 | button_callbacks.lua:2224 -> cardarea.lua:33-34 | 5d88e87 | `G38_pick` | a second pack in the same shop deals other cards; explains notes_23's 710021 table divergence at t=47 |
| G38 pack routing (Cryptid copies; Grim, Familiar, Incantation) | RULE FIX | consumables/hand.rs:207, 284 | game.py:2680-2684, 2796-2799 | card.lua:1201-1213, 1336; state_events.lua:1121-1126 | 5d88e87 | `G38p_cryptid`, `G38p_G60_grim` | as G38 (710004 t=32) |
| G60 Grim draws `grim_create` once per Ace | RULE FIX | consumables/hand.rs:274 | consumables.py:967-968, 1012 | card.lua:1322-1324 | 2a7a704 | `G38p_G60_grim` | different suits |
| G182 To Do List hand in `pairs` order | RULE FIX (Stage 0 O); unconfirmed against vanilla per Stage 0 (superseded: confirmed live upstream, 11580aa `docs/parity/gaps.md:130`; see `../stage1.md:74`) | card.rs:836-846, pools.rs:325-331 | card_factory.py:736 | card.lua:311-321 | fba36e5 | `O_todo` | the $4 payout; 12 tapes, no dollar difference followed |
| G13 re-debuff on joker/consumable add or remove | RULE FIX; unread here (discard pile under The Pillar) | cards.rs:146-148, 212-214 -> event.rs:289-292 | game.py:1297; debuffs only at draws | card.lua:641, 698 -> blind.lua:207-210 | 99737e8 | `DB_sell` | nothing reads a discard card's debuff; reconverges at round_eval; admitting G13 is a decision about the rule (it can change hand debuffs elsewhere) |
| G41 Boss Tag sets `boss_rerolled` | RULE FIX (Stage 0 X); unread under CompatGymEnv | select.rs:112-118, 132-138 | tags.py:255-256 | tag.lua:284-300 -> button_callbacks.lua:2802 | 4578ed5 | `X_bosstag` | read only for type 21 (skipped by edit (a)); boss agrees |
| G42 Coupon Tag `shop_free` | 42404f6 has no such state; unread with one Coupon Tag | tags.rs:320-321, shop.rs:54 | game.py:2858 | tag.lua:448-449; button_callbacks.lua:2932 | 660a252 | `SF_coupon` | read only by a second Coupon Tag; reconverges at the next cash-out |
| G59 Loyalty stores `loyalty_remaining` | RULE FIX, never read | joker/mod.rs:388-399 | jokers.py:1206-1218 | card.lua:3633 | 2a7a704 | `LY_loyalty` | UI only |
| G35 hand visible when played, not when leveled | RULE FIX | scoring.rs:239; `level_up_hand` scoring.rs:145 | hand_levels.py:82-84 | state_events.lua:578; common_events.lua:464-468 | 3c835fc | `SH_blackhole` | To Do List, Telescope, Obelisk, Orbital Tag pools; **obs [34], [39], [44]** (not rebuilt) |
| G53/RR D6 reroll price cleared at round end vs start | TIMING CONVENTION | round.rs:211-213 | run_init.py:414-417 | state_events.lua:271, 300-313 | 55d4b1a | `RR_d6` | no rule reads it in a round; **obs [21]** in hand play (rebuilt) |
| I Investment Tag at evaluate_round vs cash out | CONVENTION (Stage 0 I) | round.rs:349, tags.rs:120-133 | game.py:1180-1189 | | G53 | Stage 0 | deeper 710039 t=18 (later event) |
| G55 Marble Joker's Stone shuffled in | RULE FIX (new) | joker/batch_d.rs:240 | game.py:2412-2419 | card.lua:2580-2601; state_events.lua:335-349 | 62d215b | `G55_marble` | changes the deal (710041 b200_a640) |
| G37 hand grown mid-round draws at once | RULE FIX (new) | cards.rs:357 | card.py:833-834 | cardarea.lua:94-111 | 1ff4712 | `G37_sell_andy` | 7 vs 8 cards in hand (710051, Merry Andy sold) |
| G265 a lost round's queued events never run | RULE FIX (new; upstream validated live) | round.rs:37-40 | game.py:782-793 | state_events.lua:87-124 | 2c14b40 | `G265_lost_bean` | terminal state only; **obs [15]** at game over |
| G12-obs Luchador sold at blind select after a beaten boss | RULE FIX (Stage 0 B "+G12 rule part"), observation only | blind.rs:543-545 | game.py:179 + 1382 | blind.lua:276-344 (about :336); card.lua:2355-2359 | a704f30 | native replay only (see below) | **obs [123]** for one step |

## Investigation 2: secret-hand visibility (710015 b218_a500, t=17)

The pick is Black Hole (levels every hand). 42404f6 sets `visible` once `level > 1` (hand_levels.py:82-84); Lua's
`level_up_hand` changes only level, mult, chips (common_events.lua:464-468), `visible` is set in `evaluate_play`
(state_events.lua:578); Rust follows Lua (scoring.rs:239; `level_up_hand` scoring.rs:145 does not). Upstream 3c835fc
(G35). Reproducer `SH_blackhole`: level 2 on both, visible true vs false. **G35 rule fix**; obs [34], [39], [44] differ
for the rest of the run (36 steps) and are not rebuilt.

## Investigation 3: `reroll_cost` at SelectBlind (710008)

Lua: the D6 Tag sets `temp_reroll_cost = 0` at shop start (tag.lua:380-387); `new_round` resets `reroll_cost_increase`
and calls `calculate_reroll_cost(true)` (state_events.lua:300-313) using `temp_reroll_cost or round_resets.reroll_cost`
(common_events.lua:2263-2268), so the round shows 0/0; `end_round` clears `temp_reroll_cost` (state_events.lua:271): 5/null
at round_eval. Rust does the same (round.rs:211-213); 42404f6 clears at round start (run_init.py:414-417). Upstream G53
(55d4b1a). Fixture `RR_d6`: hand play 42404f6 5/null, Rust 0/0; round_eval and shop 5/null on both. **Timing convention.**

Layer rule (decision 2, outcome (ii)): column [21] = `current_round.reroll_cost / 10` (42404f6 observation.py:765, Rust
observation.rs:692); in hand play and at a game over reached from it (on a loss Rust returns before the clear,
round.rs:37-40), while Rust's `round_resets.temp_reroll_cost` is not null: [21] = (0 if `current_round.free_rerolls` > 0
else `round_resets.reroll_cost` + `current_round.reroll_cost_increase`) / 10. `rr_rule_check.py` (both sets, 7,112 steps):
applies on 25 steps, 25/25 give 42404f6's value; [21] differs nowhere else. Data access: `game_state()` exposes none of the
three fields; proposal: read them with `Game.to_dict()` on the SelectBlind step and after any joker sale in hand play (Chaos
the Clown changes `free_rerolls`, card.lua:603/660), cached for the round.

## G12-obs (deeper 710035 b218_a640, t=21 -> 22)

42404f6 keeps the beaten boss (The Hook) until the next select (game.py:179); selling Luchador at blind select disables it
(game.py:1382; jokers.py:2279-2283): obs [123] = 1. Rust reset the blind at defeat (blind.rs:543-545; Lua `Blind:defeat`
queues `set_blind(nil, nil, true)`, blind.lua:276-344; G12 a704f30); Luchador acts only on a current Boss (card.lua:2355-2359):
[123] = 0. States agree outside KNOWN_TIMING; one step; SelectBlind replaces the blind. The test misses it because its
observation gate stops at the tape's first divergence (a G57 at t=14 that reconverged at t=18). The transferred-state
reproducer is invalid: conv(S_21) carries 42404f6's stale `bl_hook` and `game.chips` 1,100 (class C); Rust disables that
boss, sees the chips beat it and ends the round. The pinned `stage0/convert.py` lacks the class B (empty blind outside a
round) and class C (chips 0) mappings: **the Stage 2 converter must apply both.** Evidence is the native replay only.

## Deeper tapes (710031-710060 x 4 configs, Mac)

`tapes_deep_py.py` = `testdata/tapes_py.py` plus: in the shop, with a free joker slot and the mask allowing it, buy the
cheapest shop joker (by cost, then index) without drawing from the generator (`S7D_<seed>_<cfg>`). `mac_run_deep.sh`, 8
processes, 4 s; `out/deep/tapes/` (240 files, 13 MB; sha256 in `out/deep/tapes_sha256.txt`); seeds 710031-710033 regenerated
on Linux byte-identical (24/24 files). The test's `replay()` on them (3,710 steps): 0 mismatches in mask, base mask,
generator, phase, reward, flags, `run/*`, 21/22, idle; `not_ported` 0; 3 table divergences, all real (G55 710041 b200_a640
t=26; G37 710051 b200_a500 t=20 and b218_a500 t=29); 2 `rng_after` mismatches on the step before a table divergence; obs 0
differing steps before a divergence, 14 after.

| Config | Runs | Steps | Blinds beaten (value:runs) | Final ante (value:runs) |
|---|---:|---:|---|---|
| b200_a500 | 30 | 880 | 0:6, 1:7, 2:8, 3:6, 4:1, 7:1, 8:1 | 1:16, 2:12, 3:1, 4:1 |
| b200_a640 | 30 | 903 | 0:4, 1:8, 2:8, 3:6, 4:3, 8:1 | 1:19, 2:10, 4:1 |
| b218_a500 | 30 | 923 | 0:6, 1:3, 2:8, 3:9, 4:4 | 1:13, 2:17 |
| b218_a640 | 30 | 944 | 0:4, 1:9, 2:5, 3:7, 4:3, 5:1, 9:1 | 1:17, 2:12, 4:1 |

## Depth tables

| | P1 | Deeper |
|---|---|---|
| tapes / with a first divergence | 120 / 42 | 120 / 46 |
| first divergence by ante (1/2/3/4) | 29/13/0/0 | 32/13/0/1 |
| tapes ending in ante (1/2/3/4) | 79/40/1/0 | 65/51/1/3 |
| first-divergence step min/median/90%/max | 5/18/31/52 | 1/20/30/99 |
| tape length median/max | 26/67 | 30/103 |
| most blinds beaten | 5 | 9 |

## Counts by class

| Class | Kind | P1 first | Deeper first | Total |
|---|---|---:|---:|---:|
| K/A6 | convention, unread | 13 | 12 | 25 |
| G57 | rule fix | 8 | 13 | 21 |
| G182 | rule fix | 3 | 9 | 12 |
| G50 | rule fix | 5 (1 with G13) | 5 | 10 |
| G13 | rule fix, unread here | 3 (+1) | 0 | 3 (+1) |
| G41 | rule fix, unread under CompatGymEnv | 2 | 3 | 5 |
| G38 pack routing (+G60) | rule fix | 3 (2 with G60) | 0 | 3 |
| G42 | state 42404f6 lacks, unread | 2 | 0 | 2 |
| G53/RR | timing convention | 1 | 0 | 1 |
| G35 | rule fix | 1 | 0 | 1 |
| G59 | rule fix, never read | 1 | 0 | 1 |
| G55 | rule fix | 0 | 1 | 1 |
| G37 | rule fix | 0 | 2 | 2 |
| G265 | rule fix (terminal) | 0 | 1 | 1 |
| **unexplained** | | **0** | **0** | **0** |

Seen but not as first divergences: G38 Standard pick, I, G12-obs.

## Proposed code changes (for the builder)

1. Extend KNOWN_TIMING (`tests/test_rs_support.py`) with A6/K costs restricted to playing-card centers, G53 fields while
   Rust's `temp_reroll_cost` is set, I at round_eval after a boss; each with its class in a comment.
2. Narrow `round_resets.(blind_choices|blind_tags)` and `sets.bosses_used` to the class A window.
3. A `(tape, t) -> class` allowlist from `out/scan_*.json`; with `JRU_P1_STRICT=1` assert every first divergence is
   classified; unread/never-read labels carry their condition (e.g. G13 touches only `areas.discard[*].debuff`).
4. Match cards by sort_id rank in `state_diff`, reading `sim.pending_deck_bottom` as the deck bottom.
5. Restart the observation gate at every step whose state differs only in conventions or unread fields.
6. Compare state before tables in `replay()` (both G37 first divergences are missed today).
7. `scripts/obs_compat.py`: rebuild [21] as above; pass [34], [39], [44] (G35), [15] (G265) and [123] (G12-obs) through.
8. Stage 2 converter: class B and C mappings outside a round; `shop_free` from tape memory if converted shop states must be
   exact.

## Coordinator decisions (not owner questions)

1. G12-obs [123]: (a) admit as the G12 rule part, observation only; (b) copy 42404f6's stale-blind disable. Helper: (a).
2. Deeper policy: (a) accept the deeper set; (b) a variant on 710061+ (never sell jokers, discard only when no play
   scores, never skip blinds) to cover Antes 3-8. Helper: (b) before the gate if T must cover later antes.

## Files and commands

Folder `notes/decisions/rust_port/stage1/classify/`: `scan.py`, `probe.py`, `repro_p1.py`, `summarize.py`, `obs_after.py`,
`rr_rule_check.py`, `replay_checks.py`, `tapes_deep_py.py`, `mac_run_deep.sh`; `out/` (scan JSONs, `summary.md`,
`p1_rows.md`, reproducer output, observation and replay checks, `upstream_gaps_md.txt`); deeper tapes moved to
`/tmp/jru/stage1_testdata/deep_tapes/` with `out/deep/tapes_sha256.txt` kept as the manifest.

```
R=~/.cache/jdvenvs/py-rust023/bin/python; P=~/.cache/jdvenvs/py-42404f6/bin/python   # each under OMP_NUM_THREADS=1 taskset -c 6
$R -I scan.py out/scan_p1.json /tmp/jru/stage1_testdata/tapes
$R -I scan.py out/scan_deep.json /tmp/jru/stage1_testdata/deep_tapes
python3 summarize.py out/scan_p1.json out/scan_deep.json > out/summary.md
$P -I repro_p1.py /tmp/jru/stage1_testdata/tapes all; $R -I repro_p1.py /tmp/jru/stage1_testdata/tapes all
$R -I rr_rule_check.py /tmp/jru/stage1_testdata/tapes /tmp/jru/stage1_testdata/deep_tapes
$R -I replay_checks.py /tmp/jru/stage1_testdata/deep_tapes out/replay_checks_deep.json
```

Script sha256 (16 hex): `scan.py` c38ce40d2e86685e, `repro_p1.py` 29e8becffda6774f. Disclosures: briefly wrote and removed
`/tmp/jru/gaps_tmp.md` (outside allowed paths); Mac-Linux byte identity checked on 3 seeds (24 files); `attribute()` labels
are heuristics, first-divergence labels checked by hand, later "downstream" labels not all.
