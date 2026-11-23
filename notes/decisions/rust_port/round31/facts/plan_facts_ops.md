# Round 31 facts (operations): archive, recounts, routing, driver, timing, tests

Written 23 Nov 2026 by an Opus 5.5 facts child for the Round 31 (LD) facts plan. Read-only: no game, no edit outside
this note, no commit. Diagnostics ran with `nice -n 10 taskset -c 0-1` on Linux. Mac access was reads only (`ls`,
`uptime`, `pmset`, `pgrep`). Scratch is `/tmp/round31_facts_ops/` (not durable). The main script is
`facts_ops.py` and its full output is `facts_ops.out`. The appendix gives the candidate-row definition and the
script's core, so the counts can be rebuilt if `/tmp` is cleared.

Terms used below:
- **The world** is the Round 29 Stage B LHF2RR78AOa4 world on 980000-980999. It takes the played LHF2RR78AOa4 game
  where Round 29 played one and the LH2RR78AOa4 control game elsewhere (Round 29's validated zero fill,
  `data/round29_lhf_980000/README.md`). It holds 3,000 games and 105 wins.
- **A candidate row** is an `lh_log` row with `hands_left == 1`, `discards_left > 0`, `lh_type == 0` (LH played) and
  `best_value == 0` (every searched option valued 0). Each row is matched to the one blind row with the same ante and
  `blind_key` whose `entry_step <= step < end_step`.
- **Hidden** means `path == "hidden"`, or `n_face_down > 0`, or `m_size > 0` (Sol's definition). **Plain** means not
  hidden.
- **Terminal** means the row sits in the game's last blind, that blind was lost, and `step + 1 == end_step`.

## O1. The archive

**Where.** `~/personal_projects/balatro_rl/archive/round29/out/B00_control` ... `B19_treatment` on Linux: 20 chunks
of 50 deals, one control out and one treatment out per chunk, 104 MB. `sha256sum -c archive/round29/sha256.txt`
passes on all 824 listed files (rc 0, run 23 Nov). The Mac copy is at the same path (102 MB, 289 entries,
`B00_control/ckpt` holds 12 files). `data/round29_lhf_980000/pairs.csv` has sha256 3dd18b89..., the value
`round30_check.PAIRS_CSV_SHA` pins.

**Format.** Each out folder holds:
- `ckpt/shop13c_s{k}+ov2_{ARM}_part{i}of4.jsonl.gz`: one JSON line per game, gzip-compressed by
  `finalize_panel.py`. Each line has these keys: `thresholds`, `identity`, `row` (89 game fields), `events`,
  `hand_events`, `blinds`, `hands`, `game_end`, `af_changes`, `af_sales`, `ao_log`, `lh_log`, `rr_log`, `rr_track`,
  `seconds`, and `lhf_exec` in treatment games only.
- `results.json.gz`: the merged job (`thresholds`, `seed_offset`, `n`, `deal_list_sha256`, `results`).
- `manifest.json`: build head e1bb69cf9, the per-copy deal lists, admission sha256, wheel, deps and identities.
- `finalized.json`: the sha256 of each ckpt file before and after gzip.

The checker readers `round27_check.read_out`, `round29_check.games_of` and `round29_record.load` read these outs.
`round30_check.world()` (`scripts/round30_check.py:92-111`) rebuilds the world from them and refuses on a pin
mismatch. Reuse it rather than writing a new loader.

The loader check reproduces Round 29's counts: 3,000 control games, 1,282 played treatment games, 3,000 world games.
Every world game's blinds and win equal `pairs.csv`.

**An LH decision row** (`lookahead_hand_rule.DECISION_COLUMNS`, `scripts/lookahead_hand_rule.py:47-48`, plus
`:467-468`) has these fields: `seed`, `step` (pre-action engine step), `k` (LH's decision index in the game, which
seeds LH's draws, `default_rng([909509, k])`), `ante`, `blind_key`, `net_type`, `net_targets`, `lh_type`,
`lh_targets` (hand slot indices), `changed`, `need` (chips still needed), `hands_left`, `discards_left`,
`n_face_down`, `n_hand`, `seeds`, `seconds`, `best_value` and `best_score`. `seeds` is the count of preview seeds
the decision used (`seeds_used`, `:192`, `:208`), not seed values.

An LHF row adds `lhf`, `path`, `pool_size`, `m_size`, `n_cand`, `guard_mark`, `guard_order`, `mark`, `v_gap`,
`shortcut` and `h2_boards` (`round29_check.LHF_ROW_KEYS`).

**A blind row** has these fields: `seed`, `blind_no`, `ante`, `slot`, `blind_index`, `blind_key`, `boss`, `target`,
`entry_step`, `entry_dollars`, `entry_hands_left`, `entry_discards_left`, `n_jokers_entry`, `entry_board`,
`end_step`, `outcome`, `end_phase`, `chips`, `target_end`, `hands_played`, `hands_left`, `discards_used`,
`discards_left`, `dollars_end`, `n_jokers_end` and `end_board`. A board is a JSON list of jokers with `ability`,
`edition`, `key`, `sell_cost` and `stickers`.

A hand row has `seed`, `blind_no`, `ante`, `slot`, `blind_index`, `step`, `hand_no`, `null`, `hand_type`, `chips`,
`mult`, `total` and `debuffed`. On all 1,249 plain candidate rows, the blind's last hand row has
`step == row step + 1`, so the executed play of the trigger row is recorded with its total.

**The first-trigger fields the archive records directly:** `step`, `k`, `need`, `best_score`, `best_value`,
`hands_left`, `discards_left`, `seeds` (as a count), `n_hand`, `n_face_down`, `lh_targets` and `net_targets` (as
slots), `ante` and `blind_key`. It also records the executed play's total (the hands stream), the blind's entry and
end boards, and `entry_dollars` and `dollars_end`.

**The fields it lacks** (an instrumented control rerun must supply them):
- **The mask** at the trigger, which decides whether a discard is legal, including Bell's forced card. No row holds
  it.
- **The hand cards.** The archive has only `n_hand` and slot indices, with no card identities, enhancements (Lucky
  cards) or deck.
- **The board at the trigger.** On the 1,249 plain candidate rows, the entry and end boards have the same joker keys
  in the same order 1,172 times and different keys 77 times. Abilities change within a blind (the JSON differs in 550
  of the 1,245). 27 rows have a `hand_events` row (SellJoker or UseConsumable during the hand) in the blind before the
  trigger. The cause of the other key changes (77 boards changed keys) is not established from the archive.
- **The dollars at the trigger.** `entry_dollars` differs from `dollars_end` in 97 of the 1,249. This matters for
  Bull and Bootstraps.
- **The LD-specific values**: the discard candidates, their sampled values, and the upper bound on the score.

**Pre-action snapshot or state hash.** The archive holds no pre-action snapshot and no state hash on any LH, blind or
hand row. It does hold engine state hashes in `rr_log`:
- `hash_before` on every RR evaluation (50,048 `eval` rows) and every RR reroll (25,634 rows).
- `hash_after` on rerolls.
- `sale_hash` and `buy_hash` on the 2,659 evaluations that traded.

RR78 fires through `replacement_rule.fire_rr` (called at `scripts/rust_scripted_shop.py:1947`) at the agent's
NextRound in scope. `fire_rr` takes `hash_before = rw.cache.game.state_hash()` once, before any rule step
(`scripts/replacement_rule.py:1496`), and writes that same value on every `eval` row of the firing (`:1513`). Each
`reroll` row adds `hash_after`, the state hash right after that reroll step (`:1441`, `:1464`). The last archived hash
before a trigger is therefore the shop's `hash_before`, or the last reroll's `hash_after` if RR rerolled. Neither is a
pre-action hash of the trigger, and AO's scripted swaps and the blind's own steps follow it.

Every one of the 1,249 plain candidate rows has an RR `hash_before` in the shop just before its blind, a median 7
and at most 14 engine steps before the trigger row (the step of the RR row, which is the firing's start). So the archive can check a replay's prefix by state hash up to that shop.
Inside the trigger blind there is no hash. There the hands stream, `hand_events` (with `step` on Round 29 routes) and
the `lh_log` rows are the only record.

The existing gates already compare these hashes. `shop25_check.strip_timing` removes only `TIMING_KEYS` (`seconds`,
`rao_seconds`, `rb_seconds`, `valuation_seconds`, `decision_seconds` and `rr_seconds`;
`scripts/shop22_check.py:104`, `scripts/shop25_check.py:128`). So `compare_games` and Round 29's "rr_log rows before
S*" prefix check compare `hash_before` and the other hash fields.

`lhf_exec` (treatment games only) records `seed`, `step`, `type` and `targets` of each executed LHF action.

**Round 30's executed-action stream.** The Round 30 Stage A outs (`archive/round30/from_mac/out/stageA_{rerun,skip,
treatment}`) carry `dc_exec`. It has one row per executed action with `seed`, `step`, `phase`, `type`, `entity`,
`cards`, `rule`, `scripted` and `key`, but no state hash.

The 36 rerun games (LHF2RR78AOa4 at run head d75ca286b) equal the archive end to end: Round 30
`stageA.json` reports `gates.end_to_end` 0, and that gate compares fills under the zero-fill rule. 14 of those 36
games are in the 1,245 and 19 are in the 1,383-game superset. The 30 skip-check games (DC arm, never bought, also
equal to the archive end to end) include 18 of the 1,245 and 21 of the superset. They are existing evidence that the current control
path replays these trigger games exactly, compared on streams rather than per action.

## O2. Recounts

**Sol's script reproduces exactly.** `recount_r2.py`, run from the round31-notes worktree, gives output identical to
`/tmp/round31_lever_sol/recount_r2.out` (`diff` empty; rerun saved as `/tmp/round31_facts_ops/recount_r2.rerun.out`).

**Opus's scripts.** `trig2.py`, `randex2.py`, `preview_check2.py` and `recon_r2.py` ran on the existing pickle
`/tmp/round31_lever_opus/r29.pkl.gz`. `load.py` was not rerun because it would overwrite the council's scratch. My
own loader (`facts_ops.py`), built straight from the archive, gives the same numbers.

| Council count | Reproduced | Source |
|---|---|---|
| 1,383 terminal last-hand all-zero plays | 1,383 terminal rows in 1,383 games | facts_ops.out, recount_r2 |
| 1,245 outside the LHF hidden path | 1,245 (copies 399 / 427 / 419, 729 deals) | facts_ops.out |
| 152 at the Ante 8 Boss, 48 / 45 / 59 by copy | 152, 48 / 45 / 59, 107 distinct deals | facts_ops.out, recon_r2 |
| 334 plain triggers on Misprint / Bloodstone / Space boards | 334 | facts_ops.out, preview_check2 (45 + 131 + 158) |

**334 against 340.** The 334 uses Sol's plain definition, which also excludes `m_size > 0`. With `n_face_down == 0`
alone (Opus's `randex2.py`), 1,271 terminal rows remain and 340 of them have a roll joker on the entry board. Both
counts use the entry board. Roll-joker keys on the end board add none.

**The 1,245 by cell** (Ante, slot: count): 4 Big 7, 4 Boss 43, 5 Small 4, 5 Big 19, 5 Boss 200, 6 Small 2, 6 Big 108,
6 Boss 340, 7 Small 8, 7 Big 150, 7 Boss 195, 8 Small 1, 8 Big 16, 8 Boss 152.

The Ante 8 Boss triggers by boss: Verdant Leaf 30, Violet Vessel 55, Crimson Heart 49, Cerulean Bell 18. Discards
left at the trigger: 1 (366), 2 (168), 3 (144), 4 (557), 5 (9), 7 (1). `best_score < need` holds on all 1,245.

**Who wrote the 1,245 rows.** 1,238 are LH v2 rows and 7 are LHF plain-path rows (`lhf == 1`). By world source:
- 659 sit in control-fill games, archived as LH2RR78AOa4 games.
- 534 sit in played-eligible LHF games.
- 52 sit in played skip-check games.

So the comparison for most replays is a fill reference. Round 30's rerun gate already compares that kind of reference,
with the identity block and arm label excepted.

**The LHF plain path and "every option valued 0" (facts-plan check 4).** Every LHF row at `hands_left == 1`,
`discards_left > 0` that played below the need is one of these:
- 7 plain-path rows, all with `best_value == 0`.
- 293 hidden-path rows with shortcut `clear` and `best_value == -1` (no search).
- 145 hidden-path rows with a searched value (139 of them at 0).

No plain-path row in that state has `best_value == -1` or a value above 0. On the 7 plain rows the logged
`best_value` is 0 exactly as on LH v2's rows. This is an archive observation, not a code proof. `lhf_rule.py:703-712`
sets the plain path's `best_value` from its ranked options, and the facts stage should confirm it in code. The world
has no `lhf_aside` rows (row field `lhf_asides` sums to 0).

**Flags on the 1,245:**

| Flag (any of these keys on the trigger blind's entry or end board) | Count | Ante 8 Boss |
|---|---|---|
| The Hook (`blind_key == bl_hook`) | 12 (Ante 4 Boss 1, Ante 6 Boss 7, Ante 7 Boss 4) | 0 |
| A roll joker (Misprint, Bloodstone, Space Joker) | 334 | 24 |
| Bull or Bootstraps | 196 | 48 |
| Business Card, Reserved Parking, Rough Gem, Golden Ticket or To the Moon | 37 | not counted |
| Mr. Bones | 0 | 0 |
| Hook or roll | 345 (1 has both) | 24 |
| Hook, roll, Bull or Bootstraps | 504 | 68 |
| None of Hook, roll, Bull, Bootstraps, Bones | 741 | 84 |

Lucky cards are deck enhancements. The archive records no hand or deck cards, so the count of triggers with a Lucky
card in hand is not established.

**Executed total against the logged `best_score` on the 1,245** (the hands stream's last hand of the blind):

| Board | Equal | Higher | Lower |
|---|---|---|---|
| Neither roll nor Hook | 900 | 0 | 0 |
| Roll joker | 45 | 131 | 158 |
| The Hook (no roll) | 7 | 0 | 4 |
| Bull or Bootstraps, no roll, no Hook | 159 | 0 | 0 |

On 131 of the 334 roll triggers the live total beat the preview, so the plain preview does not bound those boards.
The Hook's 0 higher in 11 is an observation, not a bound. The Hook removes cards before scoring, and the 4 lower
totals all come from Hook blinds (`preview_check2.py`). The 159 money boards matched exactly, which says the
preview scored those plays as the engine did. It does not show that the engine credits Bull or Bootstraps money
within a hand in general.

**The replay superset ("all archived pre-action candidate rows").** It holds 1,388 candidate rows in 1,383 games:
- 1,383 terminal rows: 1,245 plain and 138 hidden.
- 5 non-terminal rows in blinds the control cleared: (2, 980159) Ante 6 Boss, (2, 980187) Ante 7 Big, (1, 980783)
  Ante 6 Small, (2, 980783) Ante 6 Boss, and (1, 980980) Ante 6 Boss. The last one is hidden.

Each of the 5 has Mr. Bones on the entry board. The blind shows `outcome` "beaten", because Mr. Bones saved it. Each
is the first candidate row of its game, and each of those 5 games also has a terminal row inside the 1,245. Mr. Bones
was gone by then.

Under the frozen trigger (Bones boards excluded) LD would not act at these 5 rows. The first possible trigger in all
1,245 games is therefore the terminal row. The 138 hidden-only games have no plain candidate row, so LD has no
archived state to act on there.

Rows at `hands_left == 1` with a discard left in the world:

| `lh_type`, `best_value`, score against need | LH v2 | LHF |
|---|---|---|
| play, 0, below | 1,242 | 146 |
| play, -1, at or above | 3,062 | 32 |
| play, -1, below | 0 | 293 (all hidden, shortcut `clear`) |
| play, 0 < v < 1, below | 0 | 6 (hidden) |
| discard, 0 < v < 1, below | 893 | 157 |
| discard, v >= 1, below | 179 | 240 |

## O3. Routing and guards (`scripts/rust_scripted_shop.py`)

**Arms.** `ARMS` starts at `:51`.
- `LH2RR78AOa4` (`:125`): `lh=2, ao=True, lh_var=(8, 2, 4, False, 8), rr78=True`.
- `LHF2RR78AOa4` (`:132-133`): the same plus `lhf=True`.
- `LHF2RR78DCAOa4` (`:136-137`): that plus `dc=True`.

A new rule gets a flag on a copy of the baseline entry, and its module is imported only for that flag (`lhf_rule`,
`dc_rule`). Accessors such as `lhf_arm` (`:159`) and `dc_arm` read the flag.

**How Rounds 29 and 30 added a route** (the Round 30 block is `:452-531`):
1. Constants: `ROUND30_ARMS`, `ROUND30_RESERVED`, `ROUND30_HELD`, `ROUND30_ROUTES`, `ROUND30_ROUTE_ARMS` and
   `ROUND30_ADMISSION_ENV` (`:467-473`).
2. `round30_admission()` reads the env JSON. `round30_admits()` checks route, arm, range, held-block amendment and the
   named copy (`:497-515`). `check_round30_deal()` refuses reserved or held deals and DC games outside the admission
   (`:517-528`).
3. `check_deal` (`:531-547`) applies every refusal in order. It is the "LHF admission" pattern: an LHF arm is refused
   by `check_round29_deal` unless a Round 29 admission names the game, and Round 30 bypassed that with
   `if not round30_admits(...): check_round29_deal(...)` (`:545-546`).

   Because LD rides on LHF, a Round 31 arm with `lhf=True` is refused on every deal unless Round 31 adds the same
   bypass for its own admission. Both pilot arms need it: 980000-980999 lies inside `ROUND29_RESERVED`, which refuses
   every arm (the control LHF2RR78AOa4 too) outside an admission, and Round 30's route A admits LHF2RR78AOa4 only on
   its own hash-pinned rerun list. Fresh deals lie inside `ROUND30_RESERVED`, which also refuses every arm.
   `run_job` turns on hand-event steps only when a Round 29 or Round 30 admission env is set (`r29_steps`,
   `rust_shop_panel.py:380`). A Round 31 route must turn them on too, or its hand events lose the `step` field the
   prefix comparison uses. `admit_deal` (`:1667-1672`) calls `check_deal` for every deal before any cached row
   or reset (`rust_shop_panel.py:370-371`).
4. Panel side (`scripts/rust_shop_panel.py`):
   - CLI flags `--round30-production smoke|A|B`, `--round30-head` and the receipt, sizing, schedule, approval,
     amendment, reassignment and verdict file and sha256 pairs (`:820-830`).
   - `ROUND30_FLAGS`, `ROUND30_LISTS` and `ROUND30_A_LIST` (`:1676-1696`).
   - `round30_precheck` (`:1833`), which verifies the head manifest and the committed list hashes and sets the
     admission env.
   - `round30_launch_check` (`:1967`) and `round30_manifest` (`:2050`).
   - In `main`, every (copy, arm, deal) goes through `check_deal` before the pool starts (`:934-937`).

   Round 29's parts are `ROUND29_*` at `:1268-1289` and `round29_precheck` at `:1423`.

**The guards.**
- `ROUND30_RESERVED = (983000, 985999)` and `ROUND30_HELD = (953000, 955999)` (`:468-469`). Neither block was played
  (handoff, Round 30 close-out).
- Tests that pin them: `tests/test_round30.py:657` asserts the exact constants.
  `test_permission_table_row_by_row` (`:575-622`) expects every arm refused at 983000, 985999, 953000 and 955999
  without an admission (`:579-585`), route A refused at 983000 (`:599`), and route B admitting only the two Round 30
  arms at 983001 (`:600-608`).

**Lifting the guard for exactly Round 31's range** breaks these:
- If the build edits `ROUND30_RESERVED`: `:657` and the loops at `:579-585` for any edge deal that the lift releases
  (983000 is in both).
- If the build keeps the constant and adds a Round 31 admission bypass in `check_deal`, in the `:545-546` pattern:
  tests that run without the Round 31 env still pass. A new test must pin the bypass to exactly the reserved Round 31
  range and arms.

The held-block rescan tests in `tests/test_round30_check.py` (from `:1384`) and `scripts/round30_block_rescan.py:104`
read a pinned commit (`PIN = 323705a41`), so a code change does not break them. Other tests in that file run
`round30_precheck` on route B with synthetic 983000-985999 schedules (`:1271-1286`, `:1491-1503`). Whether they break
under a narrowed `ROUND30_RESERVED` is not established; a lift by a new admission bypass leaves them untouched.

**Other reserved ranges in the play path:**

| Constant | Range | Line | Refuses |
|---|---|---|---|
| `SHOP20_RESERVED` | 951000-951799 | `:175` | every arm without `--shop20-production` |
| `SHOP21_BLOCKS` | A 933150-933299, B 952000-952999 | `:201` | every arm without the stage flag |
| `SHOP22_BLOCKS` | A 961100-961249, B 962000-962999 | `:234` | as above |
| `SHOP25_BLOCKS` | A 963100-963249, B 964000-965249 | `:267` | as above |
| `ROUND27_BLOCKS` | A 964000-965249, B 966000-967999, I 968000-968059 | `:276` | as above |
| `ROUND28_RESERVED` | 976200-979999 (smoke 976200-976219, experiment 977000-979999) | `:344-345` | every arm outside the Stage 2 admission |
| `ROUND29_RESERVED` | 980000-982499 | `:407` | every arm outside route B; 981000-982499 never played and stays reserved (round30_plan section 10) |
| `ROUND30_RESERVED`, `ROUND30_HELD` | 983000-985999, 953000-955999 | `:468-469` | every arm outside Round 30 route B |
| `voucher_rule.RESERVED` | 950000-950999, 970000-971999 | `scripts/voucher_rule.py:39` | arm AOV only |
| `shop26_stage_b.STAGE_B_DEALS` | 922000-929999, 972000-972029 | `scripts/shop26_stage_b.py:59-64` | the reverse: every s26 arm is fenced inside these |

`lh_teacher.RESERVED` (920000-921999) and `shop19_money_facts.RESERVED` are facts-tool constants, not play-path
guards.

**The offer logger.** `OFFER_AREAS` and `OFFER_COLUMNS` are at `:1457-1458`. `shop_offers` (`:1461-1467`) and
`shop_offer_row` (`:1470-1477`) read `snap.raw` only, with no valuation or game call. At `:1786-1787` they append a
row per shop decision, and at `:2065-2069` a "bought" row per shop buy.

`rust_shop_panel.py --offer-log` (`:762`) turns them on. They then write an `offers` key on each ckpt line
(`:481`), `offers.csv` at record time (`:690-694`), and `offer_log` in the manifest (`:1074`, `:2106`). A cache
started without the log refuses to resume with it (`:399`).

An on/off identity check would compare, for the same (copy, deal, arm) with the log off and on:
- the per-step trace `(step, action, state_hash)` from `play_seed(trace=...)` (`:2140`);
- the row and every declared stream, timing stripped, with the `offers` key and the manifest's `offer_log` field
  excepted.

Two existing patterns do this. `scripts/shop_offers_check.py:63-71` (proof 2) checks trace identity with logging off
and on. `scripts/round30_golden.py` records per-decision digests of the observation, mask, table and action, plus
the step trace.

**Joker reorder for a new arm.**
- `tests/test_ao_rule.py:74-76` fails if any arm outside the 16-arm `LEGACY` set lacks `ao` or `ao2`.
- `:79-87` scans every `*_ARMS` constant of `rust_scripted_shop` (and named lists such as
  `rust_shop_panel.ROUND30_A_LIST`) and fails if a route names an arm without a reorder.
- `PINNED_ROUTES` (`:22-23`) must keep the existing constants. A new `ROUND31_*_ARMS` constant is scanned
  automatically, and should be added to `PINNED_ROUTES`.
- `scripts/ao_check.py` fails a finished out whose arm has no `ao_log` stream or no `changed == 1` row.
  `finalize_panel.py` runs the same check.

An LD arm built as `LHF2RR78AOa4` plus a flag inherits `ao=True` and passes.

**shop26 Stage C** (draft v0, not frozen: `shop26-stageC-.../notes/decisions/rust_port/shop26/stageC_prereg.md`,
worktree head 93b5e4c68):
- Section 8 deals: C1 evaluation 971000-971999, C1 extra 973000-973999, C2 parent scan 934000-938999, C2 ordinary
  939000-939999, screen replays of the probe block 925500-926999, and a new block such as 944000-949999 for the
  AO2-vs-AO test. It avoids 980000-980999 and records 983000-985999 and 953000-955999 as released. None of these
  overlap 983000-985999.
- Section 7 Mac time: training on the Mac only (C1 about 1.5-1.8 h), evaluation about 1.1-1.9 h per 1,000 games per
  copy, and turns taken through `mac-claim` rows.
- Section 6: a `native/` change under its own regression. The obs v2 digest covers `native/`, so if Round 31 pins
  that digest (as Rounds 29 and 30 did), a Round 31 head must not include a shop26 `native/` change.

The only `mac-claim` row in any worktree's campaign log is Round 30's (row 1086, 23 Nov 07:24Z), and that work has
ended. No claim is open.

The Mac on 23 Nov at about 22:08 SGT (its local clock): on AC power at 90%, no `rust_shop_panel` or `train_ppo` process. Its home
checkout is at d75ca286b, so it needs a pull before any build.

## O4. Panel driver and checkers

**Driver.** `scripts/rust_shop_panel.py`. `run_job` (`:340-488`) plays one (copy, arm) over a deal list in order.
With `--out` it appends each finished game to `<out>/ckpt/<agent>_<arm><tag>.jsonl`, and a restart skips games
already there. A line cut by a kill stops the resume with an error (`:391-392`). The per-game `seconds` is the
worker's wall time for that game (`time.perf_counter()`, `:481`).

Flags:
- `--lh-deal-list FILE` gives each copy its own deals; a copy without a line is skipped. On production routes it
  needs `--list-sha256`.
- `--arms`, `--agents`, `--workers` and `--chunks`.
- `--out`, `--offer-log` and the round flags.
- `--deal-list` is shop26's form.

`finalize_panel.py OUT --list FILE` gzips and verifies a finished out.

**`--chunks` and play order.** `chunk_jobs` (`:491-507`) splits each (copy, arm) list into `--chunks` contiguous
parts that run in parallel on the worker pool (`:943`). Inside one job, cells listed in the council's order still run
side by side across parts. A pilot that plays cells in that order and stops at a cap therefore needs one job per cell,
or per group of cells, run in sequence. Round 30's `stageA.sh` used this pattern: a `run` per list, an active-seconds
counter, and an `S3_SECONDS` stop between and during jobs.

**How earlier rounds launched.**
- Round 29 Stage B: `notes/decisions/rust_port/round29/stageB/stageB_mac.sh`. Per 50-deal chunk it runs the control
  job (`--round29-production B --lh-deal-list control_lists/Bkk.txt --workers 12 --chunks 4`), then finalize and
  sha256 list. It waits for the Linux committer's list token, then runs the treatment job on the derived list. It has
  a pmset power gate with `kill -STOP` / `kill -CONT` of the process group, waits while another panel runs, uses
  `caffeinate -i`, and writes markers.
- Round 30 Stage A: `notes/decisions/rust_port/round30/stageA.sh`. It runs three list jobs in sequence (treatment 533,
  skip 30, rerun 36) with `--round30-production A --lh-deal-list ... --workers 12 --chunks 12`, each with its own
  `BALATRO_CRASH_DIR`. The power gate pauses the job. `stageA_timing.txt` gets one line per job (start, end, paused
  seconds), and an S3 4-hour active cap is enforced.

**Checkers to reuse.**
- `scripts/round29_check.py` (gates `complete`, `streams`, `pins`, `prefix`, `end_to_end`, `accounting` and
  `honesty`):
  - `prefix_failures` (`:424-480`) compares non-F LH, AO and RR rows before S* (including RR state hashes), hand rows
    through S*, earlier blind rows, the divergence blind's entry fields, `rr_track` before S*, and shop and pack
    events through the divergence ante. Against an archive it checks hand events as an ordered partial check.
  - `end_to_end_failures` (`:483-494`) compares the row and every declared stream with timing and the `lhf_*` fields
    stripped.
  - `progression_failures` and `blind_row_failures` check accounting. `pin_failures` and `manifest_failures` check
    identity, wheel, models and head. `ckpt_timings` reads per-game seconds.
- `scripts/round30_check.py`:
  - `world` (`:92`) is the pinned loader.
  - `prefix_failures` (`:646`) splits the archived events into visit groups.
  - `end_to_end_failures` (`:690`) normalizes fills under Round 29's rules.
  - `machine_failures` (`:716`) checks Linux-Mac identity.
  - `crash_failures` (`:873`), `a2_pause` and `a2_correct` (`:1311`, `:1371`) handle the pause correction.
  - `classify` (`:1182`) does the sizing regions.
  - `cmd_stage_a` (`:1410`) writes the readout and sizing record.

None of these checks a per-step state hash. That pattern is in `round30_golden.py` and `shop_offers_check.py`, not in
the checkers.

## O5. Timing

Inputs, all checkpoint `seconds` on the Mac at W = 12:

| Quantity | Value | Source |
|---|---|---|
| World games, all 3,000 | mean 103.01 s, sum 309,035 s | facts_ops.out; Round 30 sizing `archive.c` 102.99 / `c0` 103.02 |
| World games, without chunks B11 and B16 | mean 102.32 s (2,700) | facts_ops.out, recount_r2 |
| Round 29 control LH2RR78AOa4 | 96.3 s (2,700, no B11/B16); 97.04 s (3,000) | round29/stageB/secondaries.md |
| Round 29 treatment LHF2RR78AOa4, played | 117.3 s (1,155); 118.64 s (1,282) | secondaries.md |
| The 1,245 trigger games | mean 125.05 s, sum 155,686 s (125.02 s on 1,137 without B11/B16) | facts_ops.out |
| The 1,383 superset games | sum 170,708 s | facts_ops.out |
| Ante 8 Boss trigger games | mean 147.96 s (152) | facts_ops.out |
| Games with no candidate row | mean 85.55 s (1,617) | facts_ops.out |
| Round 30 Stage A treatment (DC arm, pause-corrected) | t = 122.43 s (533) | round30/stageA/stageA.json `measures.timing` |
| Round 30 control rerun at d75ca286b | 98.77 s (36); ratio to archive 1.0555 | stageA.json, sizing.json `inputs.rerun_ratio` |
| Effective control c at d75ca286b | 108.71 s (c0 108.74 s) | sizing.json `inputs.c` |
| Elapsed factor f | 1.42 frozen (Round 29 S5 "observed matching chunk-pipeline overhead", round29_plan.md:372-376); Round 30 Stage A measured 1.0959 | sizing.json `pause_correction` |
| LH's own decision time on trigger rows | mean 2.14 s, p50 1.92, p90 4.77, p99 7.49, max 10.47 | facts_ops.out |

Active Mac hours = worker-seconds x f / (12 x 3600). The 1.0555 ratio comes from 36 games at Round 30's head. A
Round 31 head differs (the LD module), so the timed smoke reprices it.

**The pilot replay list.** Each replay plays the whole game from the start, because the archive holds no snapshot to
resume from.

| List, allowance | Worker-s | h at f 1.42 | h at f 1.096 |
|---|---|---|---|
| 1,245 games, archive seconds | 155,686 | 5.12 | 3.95 |
| 1,245 x 1.0555 | 164,324 | 5.40 | 4.17 |
| ... + 10 s dig per game | 176,774 | 5.81 | 4.48 |
| ... + 40 s dig per game | 214,124 | 7.04 | 5.43 |
| ... + 60 s dig per game | 239,024 | 7.86 | 6.06 |
| 1,383 superset x 1.0555 | 180,181 | 5.92 | 4.57 |
| 900 (1,245 minus Hook and roll boards) x 1.0555 | | 3.89 | |
| 741 (minus Hook, roll, Bull, Bootstraps) x 1.0555 | | 3.16 | |

Cumulative hours in Opus's cell order (x 1.0555, f 1.42; a 10 s dig in brackets):

| Through cell | Hours |
|---|---|
| Ante 8 Boss (152 games) | 0.78 (0.83) |
| Ante 8 Big and Small | 0.86 (0.91) |
| Ante 7 Boss | 1.84 (1.96) |
| Ante 7 Big and Small | 2.69 (2.86) |
| Ante 6 Boss | 4.06 (4.35) |
| Ante 6 Big and Small | 4.55 (4.87) |
| Ante 5 (all slots) | 5.28 (5.67) |
| Ante 4 (all slots) | 5.40 (5.81) |

**Identity and repeat games.**
- 30 instrumented controls at the trigger-game mean: 30 x 125.05 x 1.0555 = 3,960 s.
- 60 non-trigger LD games at the no-candidate mean: 60 x 85.55 x 1.0555 = 5,418 s.
- Together 9,378 s, which is 0.31 h at f 1.42.
- The 10-game repeat check (two runs of 10 LD replays): 10 x 132.0 = 1,320 s, 0.04 h.
- Total about 0.35 h.

**Pilot total at f 1.42.**

| Dig allowance | Hours |
|---|---|
| none | 5.75 |
| +10 s per game | 6.16 |
| +40 s per game | 7.39 |
| +60 s per game | 8.21 |

The 7 h start rule and the 8 h cap sit between the +10 s and +60 s cases, so the dig's work limit decides whether the
pilot can start.

Not priced:
- saved games that play on after a save (about 17 expected saves; continuation length not established);
- the instrumentation overhead of state-hash or digest recording (not measured);
- the timed smoke itself.

**The whole spent block (3,000 games) for comparison:** 309,035 x 1.0555 = 326,181 worker-s, which is 10.72 h at
f 1.42 (8.27 h at 1.096).

**A fresh test per 1,000 deals.**
- Controls: 3,000 x 108.71 s = 326,119 worker-s, so 10.72 h at f 1.42 (8.27 h at 1.096).
- LD replays at the spent block's trigger share (1,245 / 3,000 = 41.5%): 5.40 h (5.81 h with a 10 s dig).
- Together about 16.1-16.5 h per 1,000 deals, before skip checks, the offer log and overhead.

Against item 5(a)'s 16-hour cap, a fresh test is about 1,000 deals at most unless the trigger list shrinks (Hook and
roll exclusions) or f is nearer the measured 1.096.

## O6. Tests

`notes/minimum_tests.md` lists five checks:
1. Unit tests of the changed files, on the Mac, once at the final code.
2. One short smoke of the real job.
3. Start models and module pinned.
4. Panel validity.
5. `tests/test_ao_rule.py` plus `ao_check.py` on every panel out (`finalize_panel.py` runs it).

Anything beyond these needs a stated reason, for example a `native/` or observation change, which brings in the
golden records.

Measured durations:
- Round 30 minimum-tests item 1 on the Mac (`test_round30`, `test_round30_check`, `test_ao_rule`): 101 passed,
  2 failed, 166 s (campaign log row 1087).
- shop26 Stage B's 4-file command on Linux with 2 cores: 184 passed, 15 skipped, 1,250 s (row 864).
- The full suite: `pytest --collect-only tests` on Linux collects 2,461 tests in 8.1 s, with 1 collection error
  (`tests/test_native_W2.py`: no `balatro_native` in py-rust023), so 2,461 excludes that file. Its run time is not
  established. A full-suite run on the Mac on 12 Nov hit a 1-hour limit at an older code state (row 488).

The two Linux-only Round 30 fixture failures on the Mac (row 1087, still open in the handoff):
- `tests/test_round30.py:700` calls `pin_failures` with a platform lambda hard-coded to `"linux"`, so the Mac wheel
  (cded1ff5, macosx arm64) is refused.
- `tests/test_round30.py:773` asserts `out_platform == "linux"` on a Mac out.

Both pass every production assertion before the platform line. The fix (the tests detect the platform) was deferred
and has not landed. A Round 31 Mac test run will show these 2 failures unless the build fixes them.

## Appendix: candidate rows and the core script

`/tmp/round31_facts_ops/facts_ops.py` (output `facts_ops.out`; the rows are dumped to `candidate_rows.json`). Its
core:

```python
ARCH = Path("/home/lostcase/personal_projects/balatro_rl/archive/round29/out")
pairs = {(int(r["copy"]), int(r["deal"])): r for r in csv.DictReader(open("data/round29_lhf_980000/pairs.csv"))}
for cd in sorted(ARCH.glob("B??_control")):           # load(d): every ckpt/*.jsonl.gz line keyed (copy, seed)
    c = load(cd); t = load(cd.with_name(cd.name.replace("_control", "_treatment")))
    for key, cg in c.items():
        world[key] = t[key] if pairs[key]["source"].startswith("played") else cg

def cand(r):
    return (r.get("hands_left") == 1 and r.get("discards_left", 0) > 0 and r.get("lh_type") == 0
            and r.get("best_value") == 0)

for key, g in world.items():
    for r in (x for x in g["lh_log"] if cand(x)):
        b, = [b for b in g["blinds"] if b["ante"] == r["ante"] and b["blind_key"] == r["blind_key"]
              and b["entry_step"] <= r["step"] < b["end_step"]]
        hidden = r.get("path") == "hidden" or r.get("n_face_down", 0) > 0 or (r.get("m_size", 0) or 0) > 0
        terminal = b is last_blind(g) and b["outcome"] == "lost" and r["step"] + 1 == b["end_step"]
        # flags from json board keys on entry_board | end_board: j_misprint/j_bloodstone/j_space, j_bull/j_bootstraps,
        # j_mr_bones; hook = blind_key == "bl_hook"; executed total = last hands row of the blind
```

Pricing: worker-seconds x 1.0555 x 1.42 / 43,200, with the cell order Ante 8 Boss, Big, Small, then Ante 7, 6, 5
and 4 by Boss, Big, Small.

## Open for the facts stage

1. **The score bound on roll boards.** 131 of 334 roll triggers scored above the preview. An all-rolls upper bound
   must be built and checked to cover all 334 (facts-plan check 1). If it cannot be built, the replay list falls to
   about 900 games (3.89 h).
2. **The Hook.** 12 triggers, 0 at the Ante 8 Boss. A bound over every forced discard is needed, or these 12 are
   excluded.
3. **Money within a hand.** Whether the engine credits Bull or Bootstraps money (196 triggers, 48 at the Ante 8 Boss)
   or a Lucky card's money inside one hand's scoring is not established. The 159 exact matches do not settle it.
4. **Lucky cards in hand at a trigger** cannot be counted from the archive.
5. **The dig's work limit** decides whether the pilot fits: 6.16 h at +10 s and 7.39 h at +40 s with identity games.
   LH's own search at these rows has a p99 of 7.5 s.
6. **The replay screen.** The archive has no mask, hand, current board or dollars at the trigger. The instrumented
   controls must supply them. The RR `hash_before` in the shop before the blind is the last archived state hash,
   within 14 steps of every trigger.
7. **Code confirmation** that LHF's plain path `best_value == 0` means what LH v2's does (seen on 7 rows only).
8. **The Round 31 build** needs: a Round 31 admission bypass of `check_round29_deal`; the `ROUND30_RESERVED` lift for
   exactly the range used, with tests replacing `test_round30.py:579-608` and `:657`; a route constant added to
   `PINNED_ROUTES`; and one job per cell for the ordered, capped pilot.
9. **Timing inputs to remeasure** in the timed smoke: the head ratio (1.0555 from 36 games), the continuation of
   saved games, the instrumentation overhead, and the choice between f 1.42 and 1.096.
10. **Two Mac fixture failures** (`test_round30.py:700`, `:773`) remain unfixed.
