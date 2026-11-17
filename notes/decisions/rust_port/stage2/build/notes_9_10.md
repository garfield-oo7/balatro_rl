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

## Follow-up 1

The coordinator's decisions 8, 9 and 11 (`stage2.md`). The limits were unchanged: 1 Linux core (`taskset -c 6`), seeds
from 759001-759999 only, and no edits to `scripts/`. Files changed: `tests/parity/convert.py`, `tests/test_rs_obs_compat.py`,
`tests/test_rs_harness.py`, `tests/test_rs_rulefix_g40.py`, `stage2/build/rulefix_py.py` (new families appended; the
first 12 records are byte-identical). New files: `stage2/build/{orbital_refusal_py, g40_native_py, s1obs_py}.py`,
`copy_diff_f1.txt`, `tests/test_rs_rulefix_{g40_native, g27, debuffed_targets}.py`.

### Result

| Item | Result |
|---|---|
| Decision 8: G40 refusal | `convert(gs, hist, off, next_action=None)` raises `RefusedTransfer` and appends to `convert.REFUSED` (logger `convert`, WARNING). It does this when the state is a blind select, the Small or Big blind is on deck, that blind's tag is `tag_orbital`, and the caller's next action is SkipBlind (a list `["SkipBlind"]` or the engine action). Test with 4 controls: passes |
| Decision 8: G40 native lockstep | Both engines play from reset on the tape's game seed to the row, then SkipBlind. 15 rows, 13 matched, **13 of 13 level different hands**. Switched off (42404f6's hand in Rust's `orbital_choices`): 13 of 13 level 42404f6's hand. **Proposed for admission** |
| Decision 9: G27 | Two Ectoplasm uses: hand size 42404f6 8 -> 7 -> 6, Rust 8 -> 7 -> 5. Switched off: 6. **Proposed for admission** |
| Decision 9: debuffed targets | Wheel, Ectoplasm and Hex on a real Crimson Heart state: 42404f6 refuses the use, and on Rust the debuffed joker gets the edition. Switched off: Rust refuses. **Proposed for admission** |
| Decision 9: G23 | Admission row written. The probability line was verified at `card.lua:1470`. Reproducer as before (`test_rs_rulefix_g26.py::test_g23_found_...`). **Proposed for admission** |
| Decision 11: harness | Re-pointed (`S.walk_file`). Same tests, same counts. One explained change: the allowlist `src` check accepts `notes_9_10` (the coordinator's G42 patch) |
| Decision 11: obs compat | Lockstep unchanged: 1,054 steps, 0 differing; 463 with the layer off. Transferred states: **1,388 of 2,251 equal (Stage 1: 2,251)**. The 863 differ only in `REBUILT_COLS`, and every one is explained by mappings B/C/D/H. This is decision 10's class (below) |
| Full strict suite | see "Suite" below |

### Decision 8: the refusal, and the "0 such states" premise

`stage2.md` decision 8 says that regeneration had 0 such states. That is true of transfers that are followed by a
skip, but not of states that offer the tag. The Stage 2 data hold **15 blind-select rows with an Orbital Tag on the
blind on deck**:
- 1 in deep, 2 in tapes and 12 in tapes3 (s1plain, 360 files);
- 0 in the Stage 0 classes (43 files).

The tapes' own policy played SkipBlind on **none** of them. If the converter refused every state that offers the tag,
those 15 compare-only states would be dropped. The refusal is therefore keyed to the caller's next action: a transfer
that will be skipped is refused, and a state that is only compared still converts. Nothing in the Stage 2 data is
refused. `test_stage2_data_hold_no_orbital_skip_transfer` pins 15 offered and 0 skipped. Callers that load a
converted state and then drive it (Stage 3 transfers, C's drivers) must pass `next_action`. Without it, the refusal
cannot fire (open issue F1-2).

### Admission rows (same format as the step 9 table)

| Fix | Rust 0.2.3 | 42404f6 | Lua 1.0.1o | Upstream | Reproducer (switched-off gate) | What it changes in live play |
|---|---|---|---|---|---|---|
| **G40** Orbital Tag hand (native) | `select.rs:53-71` (three `orbital` rolls per ante at the blind-select build, over the visible hands in PAIRS_ORDER, into `game.orbital_choices`); `tags.rs:167-170` levels that hand by 3 | `engine/tags.py:231-240`: rolled when the tag is applied, over every hand (visible or not) sorted by order | `functions/UI_definitions.lua:1506-1516` (`if v.visible`, `pseudorandom_element(_poker_hands, pseudoseed('orbital'))`); `tag.lua:104-112` (`set_ability` takes the screen's hand), `:191-197` (level +3) | G40 (02c7b2b) | `test_rs_rulefix_g40_native.py` (2), with 42404f6's side in `g40_native_py.py`. 15 rows: deep 710047 t92; tapes 710020 t40, t41; tapes3 710062 x3, 710085 x4, 710086 x4, 710087_b218_a640 t91. The game seeds are the tapes' own, 710020-710087. Rust is replayed natively from reset to row t. 13 rows match 42404f6's state (the other 2 diverged earlier through classified G50 and G38 events). On all 13, Rust levels its rolled hand (always visible) and 42404f6 another one. Switched off: 42404f6's hand written into `orbital_choices` with `replace_state`; Rust then levels 42404f6's hand and every hand level equals 42404f6's, 13 of 13. Transferred states: refused (decision 8, `test_rs_rulefix_g40.py`, 4 tests) | Every skip onto an Orbital Tag (Ante 2+). Rust levels a visible hand that is fixed at the blind-select screen; 42404f6 can level a hidden hand (Five of a Kind, Flush House, Flush Five) |
| **G27** Ectoplasm's penalty grows | `consumables/run.rs:182-185` (`minus = ecto_minus`; hand size `-minus`; `ecto_minus = minus + 1`) | `consumables.py:1121-1138` returns `hand_size_mod=-1` on every use; `ecto_minus` is set to 1 at run start (`run_init.py:94`) and never changes | `card.lua:1494-1497` (`G.GAME.ecto_minus = G.GAME.ecto_minus or 1; G.hand:change_size(-G.GAME.ecto_minus); G.GAME.ecto_minus = G.GAME.ecto_minus + 1`) | G27 (gaps.md:47) | `test_rs_rulefix_g27.py` (1). `g27_two_ectoplasm`, seed 759023: two Ectoplasm and two editionless jokers. 42404f6: hand size 8 -> 7 -> 6, `ecto_minus` 1, 1. Rust: 8 -> 7 -> 5, `ecto_minus` 2, 3. After the first use the states differ only in `ecto_minus` and the target's costs (G26). Switched off (`ecto_minus` set back to 1 before the second use): 6 | The second and later Ectoplasm uses in a run: -2, -3 ... on Rust, -1 each on 42404f6 |
| **Debuffed targets** of Wheel, Ectoplasm and Hex | `consumables.rs:309-320` (`editionless_jokers`, every editionless joker, no debuff test), read by the use gate (`:228`, `:251`) and the pick (`consumables/run.rs:160`) | gate `consumables.py:456-457` (`not j.edition and not j.debuff`); the handlers' pools skip debuffed jokers (`:745`, `:1131`, `:1148`) | pools `card.lua:4209-4224` (`Card:update`, no debuff test); gates `:1533-1534` (Wheel), `:1547-1548` (Ectoplasm, Hex); the pick draws from that pool `:1467-1474` | gaps.md:142-144 | `test_rs_rulefix_debuffed_targets.py` (3 + 1 control). Real Crimson Heart, Ante 8, seeds 759024, 759025 and 759030: three editionless jokers before SelectBlind; the engine debuffs one, and the two it spares then get Foil. 42404f6 refuses the use (`IllegalActionError ... cannot be used at this time`). Rust offers it, and the debuffed joker gets the edition: Ectoplasm Negative (victim `j_greedy_joker`); Hex Polychrome with the others destroyed (`j_joker`); Wheel an edition at roll 0.052 < 0.25 (`j_lusty_joker`). Switched off (the debuffed joker removed): Rust refuses too. Control: with the debuff cleared, Rust offers the use and Negative lands | Crimson Heart (Ante 8), or any debuffed joker, when it is the only editionless one. Rust may spend the consumable on it, and 42404f6 cannot use the consumable at all |
| **G23** The Wheel's chance reads Oops! All 6s | `consumables/run.rs:58-68` (`use_edition_joker` -> `roll`); `joker/api.rs:140-148` (`roll` against `probabilities_normal`) | `consumables.py:737-742`: `prob = gs.get("probabilities_normal", 1)`. The state has no such key (the live value is `gs["probabilities"]["normal"]`, the converter's source, `convert.py:372`), so it is always 1 | `card.lua:1470` (`pseudorandom('wheel_of_fortune') < G.GAME.probabilities.normal/self.ability.extra`, verified for this row); pool `:1467-1468` | G23 (gaps.md:43) | `test_rs_rulefix_g26.py::test_g23_found_...`: two Oops, roll 0.61 (< 4/4). Rust hits and 42404f6 misses. Switched off (Rust board at `probabilities.normal` 1): misses, as 42404f6 does | The Wheel with Oops! All 6s: a chance of normal/4 on Rust and Lua, 1/4 on 42404f6 |

### Decision 11: the obs compat count

`test_transferred_states_stay_equal_through_the_env` is re-pointed:
- its cases come from `s1obs_py.py`;
- its walk rows come from `S0_WALKS`, the Stage 2 re-export.

`regen_compare.py`: 2,251 records, and every field other than the snapshot is equal. 834 injected snapshots differ,
in mapping paths only. `s1obs_py.py` differs from `obs_py.py` (`copy_diff_f1.txt`, 65 lines) in three ways:
- the converter call;
- the run history that call needs (a tracker on the walk);
- a drift check, which writes nothing: with all mappings off, the drift from the Stage 1 snapshot is 0.

**The count changes: 1,388 of 2,251 equal.** The 863 differing cases are 552 injected and 311 walk. By phase: 263
blind select, 283 shop, 276 pack, 41 round eval. Attribution (pairing with the Stage 1 file by id, seed and t;
`/tmp/jru/stage2_910/obs/attribution.json`, probe `obs/probe3.py`):
- every differing column is in `obs_compat.REBUILT_COLS` (0 outside). The columns are [13] 822, [18] [20] [124] 705,
  [19] 664, [8] 565, [7] 438, [14] 307, [226] 252, [9] 139, [122] 40, [130] 31, [125] 20, [127] 13, [126] 4;
- every one of the 863 has a snapshot that differs from Stage 1's on a path of mapping B, C, D or H:
  B+C+CHIPS+D+H 555, H 158, B+C+CHIPS+H 109, B+D 41;
- 0 cases with a snapshot equal to Stage 1's differ.

The mechanism: the Stage 2 converter writes Rust's own out-of-round values:
- H: the hands and discards refilled at cash out;
- B: the blind emptied at defeat;
- C: chips 0;
- D: the blind on deck.

`ObsCompat.installed()` (called by `install_game`) passes an installed state through until its first native round
end (`scripts/obs_compat.py:145-152`). Stage 1's converter kept 42404f6's own values in these fields, so the
pass-through showed 42404f6's numbers. The Stage 2 converter shows Rust's numbers, which the layer rewrites only after
it has seen a native hand.

This is the class `stage2.md` decision 10 already records ("`global` outside a round on installed states differs only
in the timing columns that `obs_compat` rebuilds in native play"; 860 there on notes_678's state set). The native
lockstep stays the evidence for those columns and is unchanged.

The test now asserts:
- 2,251 cases, with no differing column outside `REBUILT_COLS`;
- every difference is attributed to B, C, D or H;
- equal == 1,388, pinned so that the gap stays visible.

The attribution pairs each case with Stage 1's data (`/tmp/jru/obsdiff/cases_obs.jsonl.gz` and the `/tmp/jru/wb`
walks, `JRU_OBS_CASES_S1` / `JRU_S0_TAPES`). If either is missing, the Stage 2 checks still run, and the test skips
only after they pass. Once decision 10 is confirmed for this test, the pairing can be dropped and the Stage 1 data
retired. A fix would be in `scripts/obs_compat.py` (out of scope here). For example, the converter could stash 42404f6's
timing values in a side field that `installed()` reads.

### Suite

`JRU_P1_STRICT=1 ... tests/test_rs_*.py tests/test_fast_enumeration.py` (1 core, 12 min 09 s): **336 passed, 0 failed,
0 skipped**, 1 warning (torch, `test_rs_feat_ported.py:157`). Log: `/tmp/jru/stage2_910/suite_f1/suite.log`. The suite
ran on this worktree as it stands, with the other helper's `test_rs_feat_*` and `scripts/` edits. The run includes this follow-up's 11 tests:
- `test_rs_rulefix_g40`, 4 (2 new);
- `g40_native`, 2;
- `g27`, 1;
- `debuffed_targets`, 4.

It also includes another helper's new, untracked `test_rs_t2_replay.py` (6 tests). The coordinator's earlier strict
run had 327 tests. Before this follow-up's edits, the harness allowlist test was the one failure. After the suite run, the obs compat test changed (docstring, and the Stage 1 pairing made optional).
`test_rs_obs_compat.py` and `test_rs_harness.py` were rerun strict: 24 passed. With `JRU_OBS_CASES_S1` missing, the
transferred-state test runs its Stage 2 checks and then skips.

### Commands

```bash
B=notes/decisions/rust_port/stage2/build; PY42=~/.cache/jdvenvs/py-42404f6/bin/python; RS=~/.cache/jdvenvs/py-rust023/bin/python
taskset -c 6 env OMP_NUM_THREADS=1 $PY42 $B/orbital_refusal_py.py                       # ok true
taskset -c 6 env OMP_NUM_THREADS=1 $PY42 $B/g40_native_py.py /tmp/jru/stage2_910/rf/g40_native.jsonl.gz
taskset -c 6 env OMP_NUM_THREADS=1 $PY42 $B/rulefix_py.py /tmp/jru/stage2_910/rf/rulefix.jsonl.gz   # 16 records
taskset -c 6 env OMP_NUM_THREADS=1 $PY42 $B/s1obs_py.py ...                             # 2,251 cases, drift 0
taskset -c 6 $RS $B/regen_compare.py ...                                                  # ok, 0 other differences
taskset -c 6 $RS $B/check_seeds_910.py /tmp/jru/stage2_910/rf/rulefix.jsonl.gz /tmp/jru/stage2_910/rf/g40_native.jsonl.gz /tmp/jru/stage2_910/obs/cases_obs.jsonl.gz
#   files 3, records 2,282, seeds 700101-759030, violations 0; --control exits 1
JRU_P1_STRICT=1 JRU_OUT=/tmp/jru/stage2_910/suite_f1 taskset -c 6 env OMP_NUM_THREADS=1 $RS -m pytest -q -p no:cacheprovider -rs tests/test_rs_*.py tests/test_fast_enumeration.py
```

Data (sha256, first 16 hex characters):
- `rf/rulefix.jsonl.gz`: c49dc734450c6971 (16 records);
- `rf/g40_native.jsonl.gz`: c62080236277fd6c (15);
- `obs/cases_obs.jsonl.gz`: 9c866efde8880301 (2,251).

All are under `/tmp/jru/stage2_910/`.

### Open issues (Follow-up 1)

- **F1-1.** The obs compat count is 1,388 of 2,251 (above). It is explained as decision 10's class, but it is still a
  change from Stage 1's count. Confirmation needed (coordinator): does decision 10 extend to this test?
  - (a) yes: accept it as decision 10's class (the test pins it); recommended;
  - (b) teach `ObsCompat.installed()` to take 42404f6's timing values from the transfer (a `scripts/` change).
- **F1-2.** The G40 refusal fires only when the caller passes `next_action`. Stage 3 transfer and replay code must
  pass the action it will play; otherwise a skip of a refused state reaches Rust's panic at `tags.rs:168`.
- **F1-3.** Two of the 15 G40 rows are not compared, because Rust's state at row t already differs from 42404f6's:
  - deep 710047_b200_a640 t92: `deck[*].base.suit_nominal_original`;
  - tapes3 710087_b218_a640 t91: `deck[*].seal` and the deck order.

  These are earlier, classified Stage 1 events (attributed to G50 and G38 in the step 9 run;
  `/tmp/jru/stage2_910/rf/g40_which.py` lists them). The evidence is the other 13 rows.
- Open issue 1 above (G40 panic) is settled by decision 8. Open issue 3 is settled by decision 9 and the rows above.
  Open issue 4 is settled by decision 11 (this section).

## Follow-up 2

HEAD cce519a. The limits were unchanged: 1 Linux core (`taskset -c 6`), no seeds outside 759001-759999 (one reset seed,
759040, in a test), no `scripts/` edits, and no commits.

### 1. The two step 11 diff corrections, moved into `tests/test_rs_support.py`

- **(a) `pack.dealt`:** `norm_ids` now ranks `pack.dealt` with the same sort-id order it gives the cards (deck, hand,
  areas, and Rust's pending deck bottom). An id that no card holds gets `-1 - position`, as `t11_rs._rank_dealt` did.
  `norm_ids` is shared, so `state_diff`, `matched_diff`, and the `canon.diff(S.norm_ids(..))` residual checks
  (`test_rs_convert`, `test_rs_convert_g12`, `test_rs_g12_obs`, `test_rs_rulefix_support`) all get the ranking.
- **(b) `couponed_owned_unread`:** a new `CLASSES` row of kind "unread" for
  `$.areas.(jokers|consumables)[*].ability.couponed`. The code comment cites Lua 1.0.1o `card.lua:383` (`Card:set_cost`:
  `if self.area and self.ability.couponed and (self.area == G.shop_jokers or self.area == G.shop_booster)`) and Rust
  v0.2.3 `card.rs:871` (`if ctx.in_shop && self.ability.couponed`); I read both lines again for this note. It also cites
  42404f6 `engine/game.py:2025, 2042` (the flag is popped at a Gift Card or Egg `set_cost`).
- `t11/t11_rs.py`: `_rank_dealt` and `COUPON_OWNED` are removed, and `state_diff` is now `S.matched_diff` plus
  `S.classify_diff`. The suite has one state-diff definition. The behaviour is the same:
  - t11 ranked over the same card set;
  - t11 excluded the coupon keys from classification and added the class name, and the new `CLASSES` row gives the
    same signature and the same gate.

  `test_rs_t2_replay.py` (events equal `allowlist_t2.json` both ways) runs in the suite below.
- New tests in `tests/test_rs_harness.py`, with controls:
  - `test_matched_diff_ranks_pack_dealt`: shifted absolute ids give no difference; a swapped order and an id held by
    another card are still `$.pack.dealt[*]`;
  - `test_couponed_on_an_owned_card_is_unread`: the flag on an owned joker is unread and gated, on an owned consumable
    too; the same flag on a shop joker is a rule difference.

**Stage 1 strict P1, deep and tapes3, and the step 10 counts, rerun after the change: nothing moves.**

| Set | steps | gated | events | in_stretch_new | obs differ / excused | strict problems |
|---|---|---|---|---|---|---|
| P1 tapes | 3,342 | 3,067 | 44 | 21 | 0 / 36 | 0 |
| deep | 3,710 | 3,379 | 53 | 22 | 0 / 2 | 0 |
| tapes3 | 3,175 | 2,828 | 44 | 23 | 0 / 0 | 0 |

- Every per-tape record in the three `p1_replay.json` files is identical to the Follow-up 1 run (0 of 120 / 120 / 120
  differ). Every other aggregate is equal too.
- The 10 `tables_*.json` (step 10: states, builds, round eval, `consumable_target_info`) are identical.
- `test_rs_tables.py` and `test_rs_g12_obs.py`: 16 passed.
- The results are identical, so on these sets neither correction changes a diff: no compared Stage 1 state differs
  in `pack.dealt` ids or in an owned card's `couponed` flag.
- Outputs: `/tmp/jru/stage2_910/f2/{before,after}/`, compared by `f2/cmp.py`.

### 2. G260 in `tests/test_rs_score_saved.py`

- **Who is right:** the saved helper's "Rust 0.2.3 has no game_state()" is right about a method and wrong about a
  function.
  - `jackdaw.core.Game` has no `game_state` attribute; I checked with `hasattr` on py-rust023.
  - 0.2.3 has the free function `jackdaw.env.game_interface.game_state(game)` (v0.2.3 `jackdaw/env/game_interface.py:98`,
    `game_state_from_parts(game._g.env_state())`).
  - That function is what Stage 1's RunWrapper reads: `scripts/balatro_wrappers.py:75` (import), `:132` (StateCache),
    `:149` (`won`), `:291-293` (note 9: "game_state().won, which (unlike the raw flag) is False after a loss at that
    boss").
  - So stage1.md is right. The test docstring is corrected.
- **What the tests show:**
  - `test_real_play_debuffed_bones_loses_the_run` now also asserts, on all 4 rows, that `game_state(g).won` equals
    42404f6's `won` and that `done` is set exactly on game over. On the lost Ante 8 Crimson Heart boss: raw `Game.won`
    True, `game_state().won` False, `done` True.
  - New: `test_g260_run_wrapper_ends_the_lost_ante8_boss_as_a_loss` (2 cases). The state is installed in a RunWrapper,
    and the real play is the one PlayHand index in the action table.
    - Loss row: terminated, not truncated, `run/won` False, `cache.won` False, `cache.done` True, the raw flag True,
      reward r_loss + r_step = -1.02.
    - Control (Mr. Bones live): `run/won` True, reward 11.98 (r_win + r_blind + r_ante + r_step).
  - `test_rs_score_saved.py`: 32 passed.

### 3. Full strict suite

`JRU_P1_STRICT=1 ... tests/test_rs_*.py tests/test_fast_enumeration.py` (1 core, 13 min 33 s): **396 passed, 0 failed,
0 skipped**, 1 warning (torch, `test_rs_feat_ported.py:157`). Log: `/tmp/jru/stage2_910/suite_f2/suite.log`.
- The run started before the two new harness tests were written, so 398 tests are collected now. I reran
  `tests/test_rs_harness.py` strict on its own afterwards: 11 passed, the 2 new tests included.
- The run includes `test_rs_t2_replay.py` (step 11) on the moved diff definition, and the new G260 RunWrapper test.

### Open issues (Follow-up 2)

- None from this follow-up. F1-1 (the obs compat count under decision 10) and F1-2 (callers must pass `next_action`)
  still stand.

## Follow-up 3 (council r1)

GPT-6.1-Sol's blocking objection 2 (`notes/decisions/advisor/rust_port/stage2_sol.md`): transferred-state
observations were accepted through column exclusions. Those exclusions were the 1,388 / 2,251 in
`test_rs_obs_compat` and the 860 `obs_compat_installed` classifications in the honest A gate. HEAD bd04de4. The limits
were unchanged: 1 core (`taskset -c 6`), no new game seeds, and no commits. `scripts/rust_score.py` and
`tests/test_rs_score_*` were not touched.

### Result

| Acceptance item | Result |
|---|---|
| `test_rs_obs_compat`: transferred states | **2,251 / 2,251 equal** on every key and element |
| Native lockstep | Unchanged: 1,054 steps, 0 differing; with the layer off, 463 differ |
| Honest A gate | `global` **2,151 / 2,151 equal**. 0 `obs_compat_installed`; the class is removed from `test_rs_feat_support.honest_record`. The other counts are unchanged (dna_held_copy 3, combos 5,286) |
| Legacy A gate | Compares no `global` (keys `hand_summary`, `menu`), so it has 0 such classifications. Passes unchanged |
| Mutation controls | `test_rs_obs_compat`: 6 record fields and 5 rebuilt columns, each caught. Honest gate: 3 columns, 3 record fields and the record withheld, each reported as `global` unexplained. The unmutated record is equal |
| Pass-through control | Installed without the record (the Stage 1 behaviour), the same states differ, in REBUILT_COLS only |
| Full strict suite | see "Suite" below |

### The route

The layer is given the context it has natively. Nothing copies an observation column.

- **`tests/parity/exporter.py` `obs_record(gs)`** (42404f6 side). It reads the source 42404f6 state's fields:
  - the blind it still holds out of round: `key`, `chips`, `mult`, `boss`, `disabled`, the debuff suit, and the face
    debuff. 42404f6 keeps the beaten blind until the next SelectBlind (`game.py:179`);
  - `chips`, and `current_round.hands_left` / `discards_left`. 42404f6 resets these at SelectBlind (`game.py:180`,
    `run_init.py:382-383`); its own out-of-round changes to hands and discards are already in them;
  - the phase and `shop_return_phase`.

  The record is JSON-safe (canon form).
- **`scripts/obs_compat.py`**: `ObsCompat.installed(record=None)` and `record_from_fields(f)`. These write the
  last-round record and the post-round flag by the rules `apply` uses natively:
  - **record:** the blind's BLIND_COLS values come from its fields with the encoder's formulas (`blind_cols_of`:
    [18] `_log_scale(chips)`, [122] boss, [123] disabled, [124] mult / 4, [125]-[128] the debuff suit one-hot, [129]
    the face debuff). These are the formulas whose output the native path copies from the last hand-play row. The
    record's blind chips, chips, hands and discards come straight from the fields;
  - **rule D:** `next_on_deck` = `_NEXT_BLIND` of the slot of the blind just played (`bl_small` Small, `bl_big` Big,
    otherwise Boss);
  - **rule A:** `after_boss` = that slot is Boss;
  - **post-round:** set for round eval, the shop, or a pack opened from the shop. A pack opened from blind select (a
    skip tag's pack) is not post-round, as natively;
  - **no blind** (no round played yet): the run-start record, as `new_episode` writes it.

  `installed()` with no record keeps the Stage 1 pass-through. The native path (`new_episode`, `apply`, `_rebuild`) is
  not changed.
- **`tests/test_rs_support.install_game(env, game, record=None)`** passes the record to `installed()` (decoded from
  canon form).
- **Data:**
  - `stage2/build/s1obs_py.py` writes `obs_record` with every case. The output is
    `/tmp/jru/stage2_910/obs/cases_obs_r1.jsonl.gz` (sha256 01c429cd5962b358). Apart from `obs_record`, its 2,251
    records equal the Follow-up 1 file field for field (0 differences); snapshot drift 0.
  - For the 2.1 golden records, `stage2/build/golden_obsrec_py.py` (new) writes a sidecar per seed:
    `/tmp/jru/stage2_910/obsrec/{honest,legacy}/s*.jsonl.gz` (honest 2,151 records, legacy 2,147; sha256 of the
    concatenation c55644334522b5ad).
  - It replays golden_py's run 2 exactly (the same walk, hook and SWAP states, without the guarded Python answers).
    On every state it asserts that the converted snapshot and every observation key equal the golden record's, and
    that no golden record is left over.
  - The golden files are not rewritten. `manifest.tsv` pins them, and they are shared with the other helpers' tests.
    `test_rs_feat_support.obs_record_of(rec)` reads the record's own `obs_record`, or else the sidecar, checked
    against the record's seed, step and phase. A missing sidecar fails; it does not skip.
- Seed check: `check_seeds_910.py` on the new files gives 245 files, 6,549 records, seeds 700101-751204 (the existing
  Stage 0 and golden seeds), 0 violations.

Every installed state is now exact. No state needed an exclusion.

### Not changed, for the coordinator

- `tests/test_rs_honest_facedown.py` (not on this follow-up's edit list) still has its own copy of the old rule:
  `global` outside a round, in REBUILT_COLS only, is skipped (`_compare`, lines 53-54). Its T2 records
  (`/tmp/jru/stage2_1113/t11`) carry no `obs_record`, so `transfer` installs them with the pass-through. Making that
  test exact needs two changes:
  - `t11/t11_py.py` writes `obs_record` in its walk sidecar;
  - the rule is deleted.
- These tests still call `install_game` without a record: `test_rs_aura`, `test_rs_run_wrapper`,
  `test_rs_cap_refusal`, `test_rs_sixth_sense`, `test_rs_g12_obs`, `test_rs_convert_g12`, `test_rs_feat_ported`,
  `test_rs_harness` and `test_rs_score_saved`. They do not compare `global` with 42404f6 on an out-of-round installed
  state, so the pass-through changes nothing they assert. All of them pass.

### Opus round 1 items (R1, R3, C3b)

- **R1:** the dead `pytest.skip` and the `if paired` branches in `test_rs_obs_compat.py` are gone. The Follow-up 1
  attribution test (the Stage 1 pairing, `OBS_CASES_S1`, `LAYER_PATHS`) is replaced by the exact-equality test, its
  mutation controls and the pass-through control. The one `pytest.skip` left in the file is `_py_hands` (no 42404f6
  install); with `JRU_GATE=1` it would fail.
- **R3:** `LAYER_PATHS` is removed, which leaves one copy of the mapping path regexes: `test_rs_convert.PATHS`.
  `test_rs_convert.py::test_mapping_paths_pinned_to_convert_py` reads `MAPPING_PATHS` from the source of
  `tests/parity/convert.py` and asserts:
  - every class pattern equals the source, except B and I;
  - B and I are the stated widenings (`WIDENED`: source pattern, widened pattern, added paths, reason). Each still
    matches the source's sample paths and adds only `$.areas.deck[*].debuff` (B, class Z) and `$.game.dollars` (I);
  - the source mappings not class-tested (`E`, `CHIPS`) are listed.

  This pinning found one existing drift. `PATHS["F"]` lacked the source's `sim.pending_deck_bottom[*]` alternative,
  which `tdiff` never emits, because it folds the pending cards into the deck. It is now the source pattern.
- **C3b:** `test_rs_support.matched_diff(py, rs, skip=True)` has a `skip=False` mode: the raw transfer difference,
  with no IGNORE, BS_IGNORE or known-timing skip. `test_rs_convert.tdiff(rs, py)` is now
  `S.matched_diff(rs, py, skip=False)`, so the suite has one comparison definition.
  - Equivalence: on all 3,811 transfer pairs of the class data (the full transfer, every one-mapping-off pair and the
    history-cleared pairs), the old `tdiff` and the new one give the same key sets (0 differences). The tests read only
    the keys. The values now use `matched_diff`'s "card: a != b" form.
  - Result: `test_rs_convert.py`, `test_rs_convert_partb.py`, `test_rs_harness.py` and `test_rs_t2_replay.py` with
    `JRU_GATE=1 JRU_P1_STRICT=1`: 62 passed. Every mapping class still shows with its mapping off and never with it on.

### Suite

`JRU_GATE=1 JRU_P1_STRICT=1 ... tests/test_rs_*.py tests/test_fast_enumeration.py` (core 6, shared with the saved
helper; 73 min): **432 passed, 0 failed, 0 skipped** (`JRU_GATE=1` fails any skip), 1 warning (torch,
`test_rs_feat_ported.py:160`). Log: `/tmp/jru/stage2_910/suite_f3/suite.log`. The slowest test is the honest A gate
(414 s). The T tests (`test_rs_p1_replay`, `test_rs_t2_replay`) and the C tests pass unchanged.

### Commands

```bash
B=notes/decisions/rust_port/stage2/build; P42="taskset -c 6 env OMP_NUM_THREADS=1 $HOME/.cache/jdvenvs/py-42404f6/bin/python -I"
$P42 $B/s1obs_py.py /tmp/jru/stage2_910/obs/cases_obs_r1.jsonl.gz                       # 2,251 cases, drift 0
for m in honest legacy; do $P42 $B/golden_obsrec_py.py /tmp/jru/stage2_testdata/golden /tmp/jru/stage2_910/obsrec $m; done
JRU_P1_STRICT=1 taskset -c 6 env OMP_NUM_THREADS=1 $HOME/.cache/jdvenvs/py-rust023/bin/python -m pytest -q -p no:cacheprovider -rs tests/test_rs_*.py tests/test_fast_enumeration.py
```

### Follow-up 3, item 9 closed: `test_rs_honest_facedown.py`

- **Where the records come from:**
  - The 163 face-down fixtures (43 pack openings, 120 game overs) are written by `stage2/build/facedown_phases_py.py`.
    That script now also writes `obs_record` with each record. The output is
    `/tmp/jru/stage2_910/fd/facedown_phases_r1.jsonl.gz` (sha256 c8143d8d519ee2a4; the test reads it through
    `JRU_FD`). Apart from `obs_record`, its 163 records equal the old `/tmp/jru/stage2_678/facedown_phases.jsonl.gz`
    field for field (0 differences). The walk check (equal to `honest_arrays_120.npz`) passes.
  - The 760014 game over comes from step 11's walk, so `t11/t11_py.py` is unchanged. The layer rebuilds nothing at a
    game over (`apply` passes it through, natively too), so that record is installed without a record, as the native
    path behaves.
- **Rule deleted:** `_compare` now compares every honest key and element. The REBUILT_COLS skip for out-of-round
  `global` is gone; `F.transfer` installs each fixture with its `obs_record`.
- **New mutation control:** `test_mutation_controls_on_an_installed_pack_opening` (6 cases). It runs on a face-down
  pack opening opened from the shop, chosen so that it differs without the record. Unmutated, every key is equal. Each
  mutation makes `global` differ: a REBUILT_COLS value of 42404f6's `global` ([13], [18] or [7]), a record field
  (chips, blind chips), or the record withheld.
- **Run:** `JRU_GATE=1 JRU_P1_STRICT=1 tests/test_rs_honest_facedown.py tests/test_rs_honest_gate.py`: **21 passed,
  0 skipped** (4 min).
- No test in the suite now excludes a `global` column on an installed state.
