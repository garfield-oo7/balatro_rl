# Stage 2 build, steps 9-10: rule-fix admission evidence; Stage 1 table gate on the final converter

9 Nov 2026, Opus 5.5 helper (brief `../helper_brief_build_9_10.md`). Linux, one core (`taskset -c 6`,
`OMP_NUM_THREADS=1`). The Mac was not needed: every 42404f6 regeneration took 1-40 s and the Rust tables test 64 s on
one core. No commit, no push, no install, no sub-agent. No `scripts/` file touched. Advisor: the built-in advisor tool,
before the build and at close-out. Lua source: `/tmp/balatro_src_1.0.1o/` (present). Upstream gaps: `11580aa:docs/parity/gaps.md`
(`G` ids below). Every cited upstream fix commit is in v0.2.3 and is not an ancestor of 42404f6
(`git merge-base --is-ancestor`).

Seeds. New 42404f6 states: game seeds 759001-759022 (this build's block 759001-759999; seed searches included).
Step 10 reuses the Stage 1 seeds (710001-710090, 700101-700143). `check_seeds_910.py` on every new file: 12,080 records,
96 seeds, 0 violations. Its planted-seed control (`--control`) exits 1.

## Result

| Item | Result |
|---|---|
| Step 9, candidates with a transferred-state reproducer and a switched-off gate | G26 (with Hex), `crimson_stencil`, `dna_held_copy` (G30), `red_seal_held` and Mime (G20), `ox_matador` with Bull and Bootstraps (G09), G12 rule part: in each case Rust follows Lua, the difference is reproduced, and Rust with the effect switched off gives 42404f6's values. **Proposed for admission** |
| G40 | **Stays unadmitted.** A transferred state cannot show it, and Rust **panics** on a transferred Orbital Tag skip (open issue 1) |
| Found in step 9 (not admitted, owner questions) | G23: 42404f6's Wheel of Fortune ignores Oops! All 6s (reproduced). G27: Ectoplasm's `ecto_minus` (seen in the after-state, not reproduced through a second use) |
| Step 10, tables | **12,067 states, 48,268 builds**: 43,476 equal, 4,792 Aura-only (617 budget + 4,175 exact), **0 other**; round eval **2,056 / 2,056**; `consumable_target_info` **10,335 / 10,335**; types 21/22 0; load failures 0. The same as Stage 1, file for file |
| Step 10, strict replay | Gated steps unchanged on all three sets (3,067 / 3,379 / 2,828). Events P1 **46 -> 44** (the 3 G42 events are gone, mapping SF), deep 53, tapes3 44. `in_stretch_new` **21 / 22 / 23** (tapes3 +2: `sim.pending_cashout`, explained below). P1 strict **fails** against the unchanged allowlist. A 3-line allowlist patch makes all three sets pass strict, verified in a scratch copy (open issue 2) |
| Full suite `JRU_P1_STRICT=1 tests/test_rs_*.py` | **303 passed, 6 failed, 0 skipped** (647 s). Failures: 1 is the P1 allowlist (open issue 2). 5 are in the other helper's files, which were being changed during the run: `test_rs_feat_ported.py` (3) and `test_rs_score_cards::test_helper_bodies_byte_identical_to_42404f6[draw_gaps-*]` (2: `draw_gaps` no longer in `scripts/hand_features.py`). Every step 9-10 test passes |

## Step 9: admission table (for `stage2.md`)

The format is `stage0.md`'s rule-fix table plus the upstream id, the reproducer and its result. Rust lines are v0.2.3,
42404f6 lines are `py-42404f6` `jackdaw/engine/`, and Lua lines are 1.0.1o. Every Lua line was read from the source for
this table.

| Fix | Rust 0.2.3 | 42404f6 | Lua 1.0.1o | Upstream | Reproducer (transferred state, switched-off gate) | What it changes in live play |
|---|---|---|---|---|---|---|
| **G26** Wheel of Fortune, Aura, Ectoplasm, Hex: the edition's values and the repricing | `consumables/hand.rs:197-202` (Aura), `consumables/run.rs:150-188` (`edition_joker`: Wheel, Ectoplasm, Hex) -> `consumables.rs:343-361` -> `card.rs:876-886` (`set_edition` then `set_cost`) | `consumables.py:725-755, 1105-1160` return a bare dict; `game.py:2700-2714` `target.edition = edition` (no values, no `set_cost`); `get_edition` reads values only (`card.py:684-701`) | Aura `card.lua:1192-1199`; event `:1468-1486` (`set_edition(edition, true)`); `Card:set_edition` `:387-462` ends `self:set_cost()` (`:461`) | G26 (ca547e2) | `test_rs_rulefix_g26.py` (4 + 1 control). After the use, the states differ only in the target's edition values, its `cost`/`extra_cost`/`sell_cost`, and Swashbuckler's mult (plus `ecto_minus`, G27). Rust vs 42404f6 totals: Aura 66 vs 16; Wheel (Foil joker) 1,024 vs 546; Ectoplasm (Negative: repricing only) 630 vs 490; Hex 780 vs 390. Switched off on Rust's own state (values removed, pre-use costs restored): 42404f6's total, chips and mult in 4/4. Control: values alone or costs alone leave a difference | Foil +50 chips, Holo +10 mult, Polychrome x1.5 on cards and jokers these four consumables edition. Sell value +1 to +2 (Swashbuckler's mult, the sale money). The 42404f6-trained recipes (run07, run10) learned with no bonus (notes_12 finding 1) |
| **`crimson_stencil`** Stencil and Swashbuckler count a debuffed joker | `cards.rs:304-310` (`stencils` and `sells` over every joker), `:333-342` | `jokers.py:1118-1123` (`stencil_count` skips debuffed Stencils; `joker_count` = every joker, `state.py:430`), `:1990-1996` (Swashbuckler skips debuffed) | `card.lua:4203-4207` (Stencil: `card_limit - #G.jokers.cards` + every Stencil), `:4240-4247` (Swashbuckler: every other joker's `sell_cost`); no debuff test | gaps.md:146-148 (unnumbered; 3493613) | `test_rs_rulefix_crimson.py` (3) on the six real Crimson Heart 2.3 fixtures (engine-chosen victim: `j_joker` once, `j_stencil` five times). Rust differs on 25/25 combos per pass (legacy, low, high), in mult and total only. Switched off (the debuffed joker's sell cost 0; a debuffed Stencil replaced by a debuffed plain Joker): every compared field equal, 25/25 x 3. Control: each switch alone leaves differences | Ante 8 Crimson Heart only. Swashbuckler + the victim's sell value (always). Stencil +1 x_mult only when the victim is a Stencil. **Correction** to `stage0.md`'s row: 42404f6's Stencil counts a debuffed non-Stencil joker as Lua does |
| **`dna_held_copy`** DNA's copy is held while the hand scores | `joker/batch_d.rs:333-349` (`Kind::Before`, emplaced in the hand) | the copy is a `joker_creates` entry resolved after `score_hand` (`game.py:739-743`) | `card.lua:3411` (`context.before`), `:3501-3509` (`copy_card`, `G.hand:emplace`) | G30 (cca8384) | `test_rs_rulefix_dna.py` (2). One Steel King played first, a Steel card held: 42404f6 22, Rust 33. Both after-states hold the same cards. Switched off (DNA debuffed on the Rust board): 22, with equal chips and mult. Also 3 golden combos per pass (notes_54) | Every held-card reader on a one-card first hand with DNA: Steel, Baron, Shoot the Moon, Raised Fist, Reserved Parking. Also the copy's hand position: Rust last (emplace appends, `cardarea.lua:32-37`), 42404f6 in sorted position, so the next table's hand indices differ |
| **`red_seal_held`** and **Mime** retrigger a held card only after an effect | `scoring.rs:461-466` (`has_effect` gates the Red seal), `joker/batch_c.rs:453-466` (Mime, same test) | Red seal always (`scoring.py:779-784`); `_mime` always (`jokers.py:973-978`) | `functions/state_events.lua:797-806` (effects), `:813-818` (Red seal `next(effects[1]) or #effects > 1`); Mime `card.lua:3386-3394` (same test); Reserved Parking returns an effect only on a hit (`card.lua:3302-3315`) | G20 (b8b7d79) | `test_rs_rulefix_held.py` (3). Reserved Parking, one held King (Red seal; or Mime held), `parking` rolls miss then hit (seeds searched: 0.70 / 0.10 and 0.81 / 0.36). 42404f6 pays $1 with 2 rolls; Rust pays $0 with 1 roll. The states differ only in the money, `last_score.dollars` and the `parking` stream. Switched off (the King repeated by hand: seal or Mime removed, an unsealed copy held next to it): 42404f6's money, dollars and `parking` stream. Control: first roll a hit, Rust repeats | Only chance-based held effects show it (Reserved Parking money and the later `parking` rolls). A held card with a deterministic effect (Steel, Baron) has an effect on its first pass, so both engines repeat it. notes_54: 7 legacy golden combos |
| **`ox_matador`**, with Bull and Bootstraps: The Ox takes the money during scoring | `blind.rs:324-333` (in `blind_debuff_hand`; `:269-271` returns when disabled); `joker/batch_b.rs:72-76, 165-170, 199-205` | `game.py:745-760` (Ox after `score_hand`); Bull and Bootstraps read the pre-play money | `state_events.lua:614` (`debuff_hand` before the jokers); `blind.lua:560-569`; `common_events.lua:98-99` (instant); Matador `card.lua:3719-3725`; Bull `:3936-3940`; Bootstraps `:4046` | G09 (08860da) | `test_rs_rulefix_ox.py` (3), two joker orders, $20, High Card most played. 42404f6: total 495 in both orders, money 0, Matador $0. Rust: total 15 (Matador last) or 93 (Matador first), Matador $8, money 8, Bull and Bootstraps read $0 (or Matador's $8 buffer when Matador comes first). Switched off (Ox disabled during the play, money set to 0 after): 42404f6's total, chips, mult, hand dollars and money. The only residual is `blind.triggered` | The Ox when the most played hand is played: Matador pays on Rust only; Bull and Bootstraps score from $0. (G09's other half, the hand frozen at boss defeat, is Stage 0 class M) |
| **G12 rule part**: the beaten boss is reset, so selling Luchador in the shop disables nothing | `blind.rs:544-555` (`Event::BlindReset`, Manacle +1) | the blind is kept until the next SelectBlind (`game.py:170-185`); Luchador sold -> `_disable_active_blind` (`game.py:1380-1385, 1414-1432`) | `blind.lua:331-336` (`set_blind(nil, nil, true)` at defeat), `:340-342` (Manacle +1); Luchador only on a current boss `card.lua:2355-2358`; Manacle disable `blind.lua:386-389` | G12 (a704f30) | `test_rs_rulefix_g12.py` (1). Manacle beaten, cashed out, Luchador sold in the shop. 42404f6: hand size 9. Rust (mapping B): 8. The states differ only in `game.hand_size`. Switched off (mapping B off, the stale Manacle kept): Rust gives 9, and the disable also draws one card into the shop's hand | A permanent +1 hand size on 42404f6 after selling Luchador in the shop following The Manacle. Not reproduced here: the other stale-blind effects, such as Crimson Heart's victim staying debuffed (gaps G11/G12). Completes `stage0.md`'s G12 evidence obligation. G12-obs was admitted at Stage 1 |
| **G40** Orbital Tag hand | `select.rs:53-71` (3 `orbital` rolls per ante at the blind-select build, visible hands); `tags.rs:168` reads it | `tags.py:231-240` (rolled at tag use, every hand, visible or not) | `UI_definitions.lua:1506-1516`; `tag.lua:104-112, 191-197` | G40 (02c7b2b) | `test_rs_rulefix_g40.py` (2), a probe. The converter writes `orbital_choices` empty (A4), and Rust's skip **panics**. With 42404f6's hand written in, Rust levels the same hand. No transferred difference can be shown | **Unadmitted**: needs a native from-reset fixture on both engines. Reachable whenever a policy skips a blind with an Orbital Tag (Ante 2+) |

Found while building these (not on the candidate list, so not admitted; owner questions):

| Finding | Rust | 42404f6 | Lua | Upstream | Evidence | Live play |
|---|---|---|---|---|---|---|
| **G23** Wheel ignores Oops! All 6s | reads `probabilities_normal` | `consumables.py:737` reads `gs["probabilities_normal"]`, a key the state does not hold (the live value is `gs["probabilities"]["normal"]`, the converter's source, `convert.py:372`), so the default 1 is used | `card.lua:1470` `G.GAME.probabilities.normal/self.ability.extra` | G23 | `test_rs_rulefix_g26.py::test_g23_found_...`: two Oops, roll 0.61. Rust hits, 42404f6 misses. On the Rust board at normal 1 it misses too | The Wheel with Oops: 1/4 on 42404f6 against normal/4. Rust follows Lua |
| **G27** Ectoplasm's `ecto_minus` grows | `consumables/run.rs:183-185` | stays 1 (`run_init.py:94`) | `card.lua:1494-1497` | G27 | the `g26_ectoplasm` after-state diff: `game.ecto_minus` 2 vs 1. A second use was not played | A second Ectoplasm costs 2 hand size on Rust, 1 on 42404f6 |
| Wheel, Ectoplasm and Hex draw debuffed jokers too | (not checked) | skip debuffed (`consumables.py:745, 1131, 1148`) | `card.lua:4209-4224` (no debuff test) | gaps.md:142-144 | source only | Crimson Heart only |

## Step 9: the reproducer tests (all pass)

| File | Tests | Result |
|---|---|---|
| `tests/test_rs_rulefix_support.py` | helpers, no tests | |
| `tests/test_rs_rulefix_g26.py` | 4 G26 cases, the Wheel control, G23, the seed-block check | 7 passed |
| `tests/test_rs_rulefix_crimson.py` | real Crimson Heart states, reproducer (25 x 3), switch control | 3 passed |
| `tests/test_rs_rulefix_dna.py` | score and switched-off board, hand order | 2 passed |
| `tests/test_rs_rulefix_held.py` | Red seal, Mime, first-roll-hit control | 3 passed |
| `tests/test_rs_rulefix_ox.py` | 2 orders, Matador-first buffer | 3 passed |
| `tests/test_rs_rulefix_g12.py` | Manacle and Luchador in the shop | 1 passed |
| `tests/test_rs_rulefix_g40.py` | the panic, 42404f6's hand written in | 2 passed |

21 passed in about 1 s. The tests were written after the 42404f6 records, not test-first. Each test asserts the
difference before it asserts the switched-off equality, so a no-op switch would fail it. The crimson and G26 controls
show that each half of the switch is needed. The 42404f6 side (`rulefix_py.py`) reruns byte-identical (sha256
`827240a0f2f838b1...`).

One fixture first failed for a reason found in the fixture, not in Rust. The first Wheel record set normal 4 through
`Fx.set(normal=4)`, and 42404f6's Wheel then missed, because it reads another key (G23). The Wheel record now uses
normal 1 with a searched hitting seed, and G23 has its own record.

## Step 10: the Stage 1 tests on the final converter

How they were re-pointed:
- The inline snapshots of injected states were regenerated by copies of the Stage 1 and Stage 0 writers:
  `s1cases_py.py` (cases_py), `s1fixtures_py.py` (stage1 fixtures_py) and `s0vi_py.py` (stage0/vi export_py). They load
  `common.py` through `s1conv.py`, which makes `convert` the Stage 2 converter. Each copy keeps an `exporter.Tracker` on
  the walk, so the history is the walk's at row t. The ante-8 chain goes through its own tracker copy. The fixtures use
  the base run's history at the base state, and the cap tape starts with an empty history. Every changed line is in
  `copy_diff_10.txt`. The originals' sha256 equal the Stage 1 report's (c804a24c, 095c671f, 762e668f, common 9ebd98db).
- `regen_compare.py`: with `snap` removed, every record of every regenerated file equals its Stage 1 original (ids,
  variants, masks, cti, every config's table and generator state, py_result): **12,067 + 16 records, 0 other-field
  differences, 0 snap errors, 0 `UnauditedField`**. The no-drift check (converter with every mapping off = the stored
  prototype snapshot) is 0 on the P1 rows; on the Stage 0 rows it is 0 by rank, with 495 absolute-sort-id differences as
  Stage 1 recorded. Snapshots that differ are mapping paths only: B, C, D, H, L, P, U, R, T, A, M, SF.
- Walk states (tape-referenced cases, and the P1 replay's 42404f6 states) come from the steps 1-2 re-export: `s1plain/`
  and `classes/` in JRU_S2DATA. All 360 sidecars and 43 walks have the original row counts (+1 header).
- `tests/test_rs_support.py`: `CASES_GLOB` and `FIXTURES` default to the regenerated files (JRU_S2REGEN). `case_snap`
  reads `s1plain` (`walk_file`) and `classes/`. `tape_rows` skips header rows. `S0_TAPES` is kept for
  `test_rs_obs_compat.py` (open issue 4). `known_timing`, `CLASSES` and `matched_diff` are unchanged.
- `tests/test_rs_p1_replay.py`: the walk comes from `walk_file`. `test_rs_tables.py`: docstring only.
  `test_rs_sixth_sense.py`: the rerun check calls `s1fixtures_py.py`.
- `tests/test_rs_g12_obs.py`: the B/C normalisation is gone. The claim runs on the s1plain state. Control a is the
  prototype sidecar snapshot. Control b is `classes_p1` `off["B"]`. `RESIDUAL` is now only A6/K costs, A4 orbital and
  rng streams (H, M and L are now equal). The transfer's differing obs columns gain **[13], [14]** (mapping H writes
  Rust's refill; notes_12 finding 3): the assertion is updated with the reason. 5 passed.

Counts against Stage 1 (Stage 1 baseline rerun here from HEAD's test files in a scratch root, same data):

| Count | Stage 1 | Stage 2 converter | Why it moved |
|---|---|---|---|
| states / builds | 12,067 / 48,268 | 12,067 / 48,268 | |
| equal / Aura-only / other | 43,476 / 4,792 / 0 | 43,476 / 4,792 / 0 | |
| round eval | 2,056 / 2,056 | 2,056 / 2,056 | |
| `consumable_target_info` | 10,335 / 10,335 | 10,335 / 10,335 | |
| P1: steps, gated, events | 3,342, 3,067, 46 | 3,342, 3,067, **44** | 710020 t=18 `G42_shop_free` gone, t=21 now `G50` alone; 710025 t=11 `G42` gone. Mapping SF puts Rust's `shop_free` into the converted state, so the G42 class (42404f6 has no such state) no longer differs |
| deep: steps, gated, events | 3,710, 3,379, 53 | same | (one `in_stretch_new` entry, 710041 b200_a640 t=26, gains `sim.pending_cashout`; count unchanged) |
| tapes3: steps, gated, events | 3,175, 2,828, 44 | same | |
| `in_stretch_new` | 21 / 22 / 21 | 21 / 22 / **23** | 710071 b218_a500 and b218_a640, t=22 (round eval after The Psychic, inside the G182 stretch that opened at t=20): `sim.pending_cashout` 5 vs 6, interest on the G182 money difference. `known_timing`'s class-I window reads `blind.boss` from the 42404f6 state, which mapping B empties at round eval, so the window no longer excuses it. The prototype hid a real downstream difference here, and the converter now reports it |
| obs: steps differing / excused | 0 / 36, 2, 0 | 0 / 36, 2, 0 | |

## Commands

```bash
W=~/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade; B=$W/notes/decisions/rust_port/stage2/build; cd $W
P="taskset -c 6 env OMP_NUM_THREADS=1 $HOME/.cache/jdvenvs/py-42404f6/bin/python -I"
R="taskset -c 6 env OMP_NUM_THREADS=1 $HOME/.cache/jdvenvs/py-rust023/bin/python"
O=/tmp/jru/stage2_910/regen
# step 10, 42404f6 side (about 2 min in all)
for lo in 710001 710006 710011 710016 710021 710026; do $P $B/s1cases_py.py $O/p1_${lo}_$((lo+4)).jsonl.gz p1 $lo $((lo+4)) /tmp/jru/stage1_testdata/tapes; done
$P $B/s1cases_py.py $O/s0gap_700101_700121.jsonl.gz stage0 700101 700121
$P $B/s1cases_py.py $O/s0gap_700122_700143.jsonl.gz stage0 700122 700143
$P $B/s0vi_py.py $O/cases_vi.jsonl.gz            # needs /tmp/jru/wb (Stage 0 walks)
$P $B/s1fixtures_py.py $O/fixtures.jsonl.gz 710002 /tmp/jru/stage1_testdata/tapes
python3 $B/regen_compare.py $O/p1_710001_710005.jsonl.gz /tmp/jru/stage1_testdata/cases/p1_710001_710005.jsonl.gz   # each file
# step 9, 42404f6 side (40 s)
$P $B/rulefix_py.py /tmp/jru/stage2_910/rf/rulefix.jsonl.gz
python3 $B/check_seeds_910.py /tmp/jru/stage2_910/rf/rulefix.jsonl.gz $O/*.jsonl.gz      # --control exits 1
# Rust side
$R -m pytest -q -p no:cacheprovider tests/test_rs_rulefix_*.py
JRU_OUT=/tmp/jru/stage2_910/out $R -m pytest -q -p no:cacheprovider tests/test_rs_tables.py tests/test_rs_g12_obs.py
for d in tapes deep_tapes tapes3; do JRU_P1_STRICT=1 JRU_TAPES=/tmp/jru/stage1_testdata/$d JRU_OUT=/tmp/jru/stage2_910/out/$d $R -m pytest -q -p no:cacheprovider tests/test_rs_p1_replay.py; done
JRU_P1_STRICT=1 $R -m pytest -q -p no:cacheprovider -rs tests/test_rs_*.py
```

Data: `/tmp/jru/stage2_910/` (tmpfs: regenerate with the commands). The regenerated files (sha256 prefixes) are:
- p1: 9b241bb6, 2d0591b1, 2a018bdd, d2fe6b0f, c091e2cc, 3441200b;
- s0gap: abc44d5c, 5dcc85b1;
- fixtures: b4efc17e;
- cases_vi: 51b1c6a3. `s0vi_py.py` keeps export_py's `gzip.open`, so this file's bytes carry an mtime; compare its
  content, not its bytes.
- rulefix: 827240a0.

## Open issues

1. **G40: Rust panics on a transferred Orbital Tag skip** ("an Orbital Tag carries its hand", tags.rs:168). The
   converter writes `game.orbital_choices` empty (A4, unread so far), and 42404f6 holds no roll to write. Native Rust
   play is unaffected. Any transferred blind-select state that skips a blind with an Orbital Tag (Stage 3 transfers,
   any replay from a converted state) crashes. Options:
   - (a) the converter rolls the ante's three hands as Rust's `blind_select_build` would (needs the `orbital` stream,
     which A4 also drops);
   - (b) such transfers are refused and logged.

   Recommendation (a), tested against a native Rust run. (a) is possible only if the converter also stops dropping
   `rng.streams.orbital` (A4 drops it today). Coordinator or owner question.
2. **P1 strict allowlist** (`tests/test_rs_allowlist.py`, outside this brief's edit list): its `p1_710020_b218_a500`
   and `p1_710025_b218_a500` entries still expect the three G42 events that mapping SF removed. Proposed edit:
   - 710020: delete the t=18 `G42_shop_free` entry, and change t=21's signature to `["G50_suit_tiebreak"]`;
   - 710025: delete the t=11 entry.

   **Verified in a scratch copy** of `tests/` (`/tmp/jru/stage2_910/patchroot`): with the patch, all three sets pass
   `JRU_P1_STRICT=1`. Diff: `allowlist_patch_10.diff`. Deep and tapes3 pass strict without it too. Opus R3 (Stage 1) asked to pin `in_stretch_new` at 21 / 22 / 21: tapes3 is now
   23, for the reason above. Whoever pins it should pin 21 / 22 / 23 and cite this note.
3. **Owner questions from step 9:** G23 and G27 (new, Rust follows Lua, reproduced or after-state evidence only), and
   the debuffed-joker eligibility of Wheel, Ectoplasm and Hex (source only). Each needs an admission row or an owner
   ruling before the Stage 2 gate. G23 changes live play wherever Oops is held with a Wheel.
4. Two tests outside the step 10 list still read prototype-converted states; both pass:
   - `tests/test_rs_obs_compat.py`: `OBS_CASES` = `/tmp/jru/obsdiff/cases_obs.jsonl.gz`, walk rows from `/tmp/jru/wb`.
     Re-pointing it needs its own regeneration (stage1/obsdiff).
   - `tests/test_rs_harness.py`: `WALK` = `S.TAPES/w710002_b200_a500.jsonl.gz`, the prototype sidecar.
5. The suite run overlapped the other helper's edits to `scripts/hand_features.py` and the new `test_rs_feat_*.py` files.
   The 5 failures there are theirs. A clean suite run is needed once both helpers are done.
6. The Stage 1 tests that share `test_rs_support` now also run on the regenerated data: `test_rs_aura`,
   `test_rs_run_wrapper` and `test_rs_cap_refusal`. All pass.
7. **The class-A and class-I windows of `known_timing` are dead code for the final converter.** `after_boss` reads
   `blind.boss` from the 42404f6 state, and mapping B empties the blind at round eval, so the windows never open. The
   mappings A and I replace them. The evidence that A and I reproduce Rust at every post-boss round eval in the data:
   the gated steps are unchanged on all three sets (3,067 / 3,379 / 2,828) with the windows closed. The only case the
   closed windows let through is the real G182 interest difference (tapes3 710071 t=22). A later cleanup can delete
   the windows, keeping that case.
8. **Correction to `stage0.md`'s Stencil/Swashbuckler row** (from the crimson reproducer): 42404f6's Stencil counts a
   debuffed non-Stencil joker, as Lua does (`joker_count = len(jokers)`, `state.py:430`). It skips only a debuffed
   Stencil. Swashbuckler differs whenever a joker is debuffed. Stencil differs only when the victim is a Stencil.
