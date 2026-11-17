# Stage 0 council review, round 1: Opus 5.5

Reviewer: Claude Opus 5.5 (`claude-opus-5-5`), 9 Nov 2026. Brief: `stage0_brief_r1.md`. Reviewed at commit e90d8d5
(branch `jackdaw-rust-upgrade`). Plan sha256 checked: 3ea36fa8...1d1be (matches). Read-only except this file. Diagnostics
ran on one core (`taskset -c 7`, load about 1.0 on 16 cores), game seed 700103 only, scratch files in `/tmp/s0rev_opus/`.
Before writing I consulted the built-in advisor tool (Claude Fable). It confirmed objection 2 (I had already found
that no reader audit exists), pushed for measuring the missing readers, and added the `hand_pool` and Python Steel Joker
checks. I checked each of its points against the code before using it.

## Verdict

**AGREE WITH CHANGES.** All ten plan items (i)-(x) have prototype results, and every route I checked holds up. I found no
case that has neither a route nor a question. The gate text still needs two things that are missing: an owner
question that has actually been raised (objection 1) and the reader audit the plan names in (iv) (objection 2). I agree
once objections 1 and 2 are made. Objections 3-9 are refinements that later stages can settle under their own gates.

## Objections

**1. BLOCKING (a change, not new work): raise the C3 frozen-count owner question at this gate; do not leave it
"predicted".** Evidence: `stage0.md` section "Owner questions raised at this gate" says "Predicted, not yet raised (each
becomes a question only if its stage's parity inputs contain the case)". The gate is "every case exact by some route,
or an owner question". This case is known **not** to be exact in general:
- `deckvalue/out/float_check.txt`: on the C3 diagonal rc = pc + 1, Steel pc 37 and Stone pc 18 miss.
- My wider search (`/tmp/s0rev_opus/fl.py`, plus or minus 20,000 ulps around `extra * pc / rc`) found no exact `extra'`
  for Steel 37 or Stone 18. The reachable values step over the target: Steel `1 + x*38` goes 8.399999999999999 ->
  8.400000000000002 (target 8.4); Stone `x*19` goes 449.99999999999994 -> 450.00000000000006 (target 450).
- Both formulas match the float model on both engines. Rust `joker/batch_b.rs:122-125` `xmult_mod(1.0 + extra * tally)`
  and `stone_joker` `chip_mod(extra * tally)`. 42404f6 `engine/jokers.py:1066-1073` `1 + extra * steel_tally` and
  `:1056-1063` `extra * stone_tally`.
- The tally is rewritten on the joker every frame (`cards.rs:253-332` `update_cards`, called at `game.rs:248` on load
  and `:317` per event), so no stored-tally edit exists.

The case occurs whenever Steel Joker or Stone Joker is held and C3 values The Chariot, The Tower, or Death copying a
Stone card. The trigger is the joker alone: 144 of 144 Chariot and Tower valuations in `c3_visits.json` had over-count
permutations. Training and panel play will reach it outside the parity inputs. So the port's behaviour when the
per-board check fails has to be decided before Stage 3 builds `deck_value`, whether or not the parity inputs contain
the case.

Exact change: move question 1 to "raised at this gate" with the measured facts, and add these points.
(i) Option (b) "admit Rust's count" and option (c) "leave the case out" are neither a named rule fix nor Aura. They are
project-side valuation changes and need an explicit owner amendment under plan section 1.
(ii) My recommendation: (a). Use the joker-parameter route where the effect check `fl(1 + e'*rc) == fl(1 + e*pc)`
(Steel) or `fl(e'*rc) == e*pc` (Stone) passes, trying the naive ratio first and then float neighbours. This is a pure
float computation the port can run with no Python. Where the check fails, an owner-chosen fallback ((b) or (c)) applies
only to that board, and the port logs it with its count.
(iii) Optional, to shrink the residual: when the Chariot target is in the **played** combo, the after-Tarot card can be
put on the Rust board unenhanced, with one enhanced pad added to the deck. A played Steel card has no scoring effect, so
that combo is exact with no float issue. It needs one board per combo split (more `from_dict` calls), so measure it
before adopting it.

**2. BLOCKING (a document, plus small tests where they are missing): write the frozen-field reader audit that plan row 0
(iv) names ("every other reader the audit finds").** I found no such list in `stage0.md` or the item reports. The (ii)
audit covers RNG keys and the (x) audit covers `blind.chips`; neither covers frozen-field readers. Starting points:
- Rust per-frame derived fields, `cards.rs:253-332`: Steel Joker, Stone Joker, Cloud 9, Driver's License, Joker
  Stencil, Swashbuckler, Throwback, Temperance.
- Readers of the view's frozen fields (plan section 3): money (Bull, Bootstraps), `hands_left` (Acrobat, Dusk),
  discards (Banner, Mystic Summit), deck count (Blue), `playing_cards_count` (Erosion), joker count and slots (Stencil,
  Abstract), sell values (Swashbuckler), skips (Throwback), and anything else a grep of 42404f6 `jokers.py` for
  `ctx.game.` finds.

Exact change: a table in `stage0.md` with one row per reader: the field, the callers it matters to, and the route plus
evidence (a tested file, or an argument the reviewers can check). I ran the missing shop C stage-1 readers myself. On
seed 700103 (`full` variant, 8 samples), with `iii/shopboard_py.py` and `shopboard_rs.py` copied to `/tmp/s0rev_opus/`,
`HERE` pinned, `raw["skips"] = 3`, and five boards added (Stencil; two Stencils, one Negative, + Joker; Swashbuckler +
Abstract + foil Joker + Egg; Throwback + Fortune Teller + Stencil; a six-joker board with a Negative Zany), every board
was exact: **25/25 boards, 800/800 combos** ("rd_*" 32/32 each). Stencil and Throwback visibly fired (x5 on
`rd_stencil`; 52 x 3 x 1.75 = 273 on `rd_throwback_ft`). The coordinator can paste those rows. The other callers
(lookahead, discard menu, `BoardSequence`) need either a row stating why these readers cannot differ there (the board's
jokers and slots are the live ones) or a test. Note: 42404f6's Stencil skips debuffed Stencils (`jokers.py:1119-1125`);
Rust's `update_cards` counts all of them. That is a possible difference on a boss board that debuffs jokers. Put it in
the audit as a Stage 2 fixture.

**3. REFINEMENT: the C3 case-table row overclaims "every Tarot", and the Tarot step itself is untested.**
`deckvalue/report.md` tested 7 Tarot kinds. `c3_visits.json` shows C3 valuing 15 kinds (also Magician, Lovers, Justice,
Hierophant, Devil, Moon, Sun, World). I ran the missing 8 (`dv_py.py`/`dv_rs.py` copied, only `TAROTS` replaced) on
700103 `main`: **38,605/38,605 combos exact, 8,960 boards, 280 targets, 0 pad-infeasible** (all 7 joker sets; Magician's
Lucky rolls on the `NOPEEK` stream included). Command:
`dv_py2.py /tmp/jru/wb/w700103.jsonl dv700103_more.jsonl main 16`, then `dv_rs2.py dv700103_more.jsonl`, both on
`taskset -c 7`. Separately, `dv_rs.py` builds the after-Tarot hand from **Python's `apply_tarot` dicts** (`changed`,
`dv_rs.py:46-49`), not from Rust `UseConsumable` on a clone holding the Tarot dict, which is the route in plan section 1's
inventory row. Change: the row reads "pad route exact for the scoring of a given after-Tarot pool, 15 of 15 valued
Tarot kinds". Add a Stage 3 obligation that Rust `UseConsumable` produces Python's after-Tarot dicts per Tarot kind (Death
copy fields, Strength rank wrap, Hanged Man destroy, suit changes, The Wheel excluded as not valued).

**4. REFINEMENT: the Bootstraps citation is incomplete.** `stage0.md` (and the frozen plan) cite Rust
`joker/batch_b.rs:72-75, 165-169`. 72-76 is `dollars_with_buffer` and 165-170 is Bull. Bootstraps' read is
`batch_b.rs:199-203`. Add it to the rule-fix row.

**5. REFINEMENT: size the `lucky_money` stream edit to the board.** `i/bounds_rs.py:30-36` searches a stream state whose
next **12** rolls clear 5/15. A combo can roll `lucky_money` more often than that: 5 scored Lucky cards x (1 + Red seal +
Dusk + Seltzer) is already 20 rolls. Stage 2 must size n to the board's worst case, or assert after each preview that
the stream advanced at most n times. The "roll exactly 0.0" caveat is acceptable as stated (Stage 2 asserts it,
deterministically per board).

**6. REFINEMENT: flag G182 and G09 as unconfirmed against vanilla.** `conv_classes/report.md` class O says Rust's To Do
List order comes "from a probe (upstream says a live capture should confirm)", and M's tie rule rests on the same LuaJIT
`pairs` order. Both carry source lines and reproducers, so they are admissible as named candidates. G182 changes
dollars, so their rows should say the vanilla behaviour is unconfirmed. Each stays to be admitted only where parity shows
it.

**7. REFINEMENT: (x) open items need named routes, not only a list.** "Destruction by a joker (not Glass): no route yet"
(`x/report.md` Limits): Sixth Sense destroys a played 6 on the first hand of a round and creates a Spectral, which can
happen in a sequence. Name the route (restore from the pool as for Glass, drop the created consumable) as a Stage 3
obligation. Vampire, Midas Mask and Strength-like changes join the frozen-count class. Say which direction pads can fix
(Vampire lowers Rust's Steel count: pads can add; Midas raises the enhanced count: License stays safe while hand plus
deck stays under 16).

**8. REFINEMENT: (vii) is narrow (no jokers, Antes 1-2).** That is acceptable for Stage 0. Stage 1's T on 30 seeds and
Stage 3's T (greedy + C, lookahead + C) are the real tests; `stage0.md` should say so.

**9. REFINEMENT: `hand_pool` is exact by argument.** 42404f6 `hand_pool.py:30-40` `hand_best` is "the body of
Valuation's loop" on the same scoring-view blob with `set_rng_mode("independent", seed_base + k)`. I accept the argument
for Stage 0. Stage 3's A gate must include `hand_pool`'s per-hand outputs.

## Answers to questions 1-5

**Q1 Gate.** Every plan item (i)-(x) is covered:
- (i): 260 states, 13 variants, low and high bounds, `dollars` included. Lucky at normal 8 uses three real Oops jokers
  (`i/bounds_py.py:30, 59`). Matador x boss and Bell are covered.
- (ii), (iii), (v), (vi), (viii), (ix), (x): covered as reported.
- (iv): the swap, swap + low and pad routes, and `deck_value`.

Missing or exact only by an argument:
- the reader audit (objection 2);
- Tarot kinds (objection 3, now closed by my run);
- `hand_pool` (objection 9, accepted as an argument);
- the C3 frozen-count case, which is not exact and is not yet a raised question (objection 1);
- (i) Oops x2 with Lucky (normal 4), not run. The route is the same as normal 2 (N = 1e-300; Bloodstone fires at
  odds = N). I accept it as a Stage 2 fixture.

The case x route table matches the items except for the C3 row wording (objection 3).

**Q2 Rule fixes.** `dollar_buffer` is correctly named. I verified Rust `batch_b.rs:72-76, 165-170` and 42404f6
`jokers.py:1076-1081, 1185-1196`, with Bootstraps' Rust line missing (objection 4). Its reproducers and gates are in (i)
(476/476, Tooth 14/14), (iii) (33/33) and (x) (7/7).

G22 is correctly named. Rust `batch_c.rs:183-187` checks `consumable_room()` before `roll("8ball")`. 42404f6
`jokers.py:2105-2108` always rolls. That Lua checks room first is the report's citation (`card.lua:3106-3120`,
b8e8bba); I did not read the Lua source. Score unaffected.

G203 and G206 are real legality differences. G206 is handled by edit (b), G203 by edit (e) (Q3).

The transfer-step classes are correctly split. The conventions (B, Z, D, T, A, C, H, U, R, P, K, S, J, BT, I) and the
converter gap (L, plus F's half) are project-side converter mappings, not rule fixes. The plan handles them through the
converter, and none of them is listed as a rule fix. G38 (pick to the deck bottom) agrees with my recollection that Lua's `CardArea:emplace` inserts at index 1 for a
deck. I did not check it against the Lua source here, so its admission should cite that line. G182 and
G09 are the weakest (objection 6). None of the listed rule-fix candidates is really a project-side difference that must
be rebuilt. The classes needing tape history (A, M, F) are a converter design requirement, recorded correctly.

**Q3 Edit (e).** Accept (e). Reasons:
- It is the same kind of measure as (b): legality the agent was trained under, kept so indices keep their meaning
  entry for entry.
- The cost is nil. The shop follows round eval, and any sell is still available there.
- With the sells off, (vi) shows 171/172 native runs equal to game over, the one left being G38.

Admitting G203 would shift round-eval `UseConsumable` indices for every trained policy for no game benefit. Conditions:
- The Stage 1 test asserts the round-eval table equals 42404f6's entry for entry.
- `stage0.md` records that G203 is then never admitted: a rule fix the policy cannot use.
- Since (e) changes only the compat mask, nothing in the engine changes.

**Q4 Routes.** Sound, and faithful to section 3 with the refinements above.
- **Provenance.** No live RNG value is copied. `NOPEEK` and `SEQ` boards are seed-only ((ii) provenance 48/48 with a
  control). The `lucky_money` state is searched from the board's own seed hash (`bounds_rs.py:30-36`).
- **Frozen fields.** Reproduced by swap and pad, and checked with controls: deckvalue `nofix` 1,653 differences, (x)
  four negative controls.
- **Low/high edits.** The per-joker `odds` edits are exact.
- **Pad, swap and swap + low.** Exact on the tested readers.
- **The `debug_add` refill class rule.** Conservative: it excludes full-deck readers, per-card non-default fields and
  random boards.
- **`BoardSequence`'s undo list.** Cites source lines per side effect and has negative controls.
- **Converter.** Needs tape history for A, M and F. That is correctly stated as a Stage 2 converter requirement.
- **Approximation.** None found. The only non-exact route (the joker parameter at some counts) is reported as such.

**Q5 Open items.** Acceptable as Stage 2/3 test obligations:
- (x)'s untested cases, given objection 7's named routes;
- (vii)'s scope;
- Oops x2 with Lucky;
- Stage 1's coverage list from (vi) (Spectral packs, targeted cards in Buffoon/Celestial packs, Ante 8, Negative at
  full slots, stickers).

Not acceptable as a later obligation: the C3 frozen-count class's owner question (objection 1). It needs to be asked
now, because the non-exactness is already established and production will reach the case. The reader audit (objection
2) is a Stage 0 deliverable by the plan's own text.

## What I verified

- **Plan.** sha256; section 1 (allowed differences, compatibility measures); section 2 row 0 (gate); section 3 (routes,
  `BoardSequence` items 1-8, bounds, `_passives`).
- **Rust v0.2.3 (cb8bb1b), read with `git show v0.2.3:...`, no checkout change.**
  - `joker/batch_b.rs:74` (`dollars_with_buffer`), `:122-125` (Steel), Stone Joker, `:167-170` (Bull), `:199-203`
    (Bootstraps).
  - `joker/api.rs` `buffer_dollars`; `card.rs` `get_p_dollars` (`lucky_money` 1 in 15) and `lucky_mult` (1 in 5).
  - `joker/batch_c.rs:183-187` (8 Ball room check).
  - `cards.rs:253-332` (`update_cards`, per-frame tallies and the reader list); `game.rs:248, 317` (call sites).
- **42404f6 (`py-42404f6`).** `engine/jokers.py:1056-1073` (Stone, Steel), `:1076-1081` (Bull), `:1112-1128` (Stencil,
  debuff skip), `:1185-1196` (Bootstraps), `:1894-1901` (Throwback), `:1987-1992` (Swashbuckler), `:2100-2112` (8 Ball).
- **Frozen checkout.** `hand_pool.py:30-40`.
- **Code read.** `deckvalue/dv_py.py`, `dv_rs.py`, `float_check.py`; `i/bounds_rs.py:30-68`; `i/bounds_py.py` variant
  list; `iii/shopboard_py.py`.
- **Reports read.** `stage0.md`, `deckvalue/report.md`, `vi/report.md`, `x/report.md`, `conv_classes/report.md`;
  campaign TSV rows from 2026-11-08T17:33Z on.
- **Runs (seed 700103 only, one core).**
  - The 8 extra Tarots: 38,605/38,605.
  - 5 extra reader boards: 25/25 boards, 800/800 combos.
  - The float search: Steel 37 and Stone 18 have no exact `extra'` within 20,000 ulps; Steel 19 is fixed at 1 ulp.
  - Scratch scripts and outputs are in `/tmp/s0rev_opus/` (`dv_py2.py`, `dv_rs2.py`, `rs.txt`, `sb_py2.py`, `sb_rs2.py`,
    `sb_rs.log`, `fl.py`). They are not durable. The edits are the `sed` lines in objections 2 and 3, so the
    coordinator can regenerate them into `stage0/`.
- **Taken on the coordinator's spot-check, not re-summed by me.** (vi) 8,404/8,832; (x) 1,584 / 528 / 171 of 176; (ii)
  1,109/1,109; (vii) 30/30; converter classes 207 -> 90; deckvalue totals 30,444 / 134,892. I read the deckvalue
  `out/batch.txt` tail (fail modes) and `float_check.txt` directly.

## Reproduction of my scratch runs

From the repo root, with `S=notes/decisions/rust_port/stage0` given as an absolute path. Both copies replace the
`HERE = ...` line with `HERE = '<absolute $S>'`, because `-I` runs the copies from `/tmp`. Run everything with
`OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 taskset -c 7`.

**Objection 3 (8 more Tarots).** Copy `$S/deckvalue/dv_py.py` and change only the `main`/`pack` Tarot list (jackdaw
spells Hierophant `c_heirophant`):

```python
    TAROTS = ["c_magician", "c_lovers", "c_justice", "c_heirophant", "c_devil", "c_moon", "c_sun", "c_world"]
```

```bash
~/.cache/jdvenvs/py-42404f6/bin/python -I dv_py2.py /tmp/jru/wb/w700103.jsonl dv700103_more.jsonl main 16
~/.cache/jdvenvs/py-rust023/bin/python -I dv_rs2.py dv700103_more.jsonl
# TOTAL {'boards': 8960, 'combos': 38605, 'equal': 38605, 'inf_boards': 0, 'inf_combos': 0, ...}  (60.5 s)
```

**Objection 2 (reader boards).** Copy `$S/iii/shopboard_py.py`. Insert these entries after `"empty": [],` in `BOARDS`:

```python
    "rd_stencil": [J("j_stencil")],
    "rd_stencil2_neg": [J("j_stencil"), J("j_stencil", {"negative": True}), J("j_joker")],
    "rd_swash_abstract": [J("j_swashbuckler"), J("j_abstract"), J("j_joker", {"foil": True}), J("j_egg")],
    "rd_throwback_ft": [J("j_throwback"), J("j_fortune_teller"), J("j_stencil")],
    "rd_full_slots": [J("j_stencil"), J("j_abstract"), J("j_swashbuckler"), J("j_joker"), J("j_jolly"), J("j_zany", {"negative": True})],
```

and insert `raw["skips"] = 3` on the line before `out = open(out_path, "w")`. The converted base then carries
`game.skips` 3 and `joker_slots` 5.

```bash
~/.cache/jdvenvs/py-42404f6/bin/python -I sb_py2.py /tmp/jru/wb/w700103.jsonl sb700103.jsonl 8 full
~/.cache/jdvenvs/py-rust023/bin/python -I sb_rs2.py sb700103.jsonl
# 25 boards, each 32/32 EXACT; previews 800
```

**Float search (objection 1).** For Steel (`1.0 + x*rc`, target `1 + 0.2*pc`) at pc 37 and 19, and Stone (`x*rc`, target
`25*pc`) at pc 18, with rc = pc + 1: step `math.nextafter` from `x0 = e*pc/rc` up to 20,000 ulps each way and test
equality. Result: Steel 37 none, Steel 19 at +1 ulp, Stone 18 none.
