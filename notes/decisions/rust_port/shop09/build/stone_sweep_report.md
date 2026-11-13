# shop09 Stone preview sweep: report

The runtime regression evidence that plan `notes/decisions/shop09_plan.md` section 2 ("Preview fail-closed") asks for.
It tests the static audit `notes/decisions/rust_port/shop09/stone_audit.md` at run time. It is not a certificate
(plan section 2). Run on the Mac, 13 Nov 2026, by an Opus 5.5 sub-agent of the shop09 build thread. The code under
test is the frozen v2 code: the v2 digest of every run is `7d6e2895...0357`, equal to the `V2_DIGEST` line of the
718fa86 clean pass (`~/jru/shop09_work/clean3/STATUS`).

**Result: pass.** On the Python route all 150 jokers give identical pairs on every variant. Only Vampire and Midas Mask
differ in the probe run, and both are in the suppression set. The positive control fires. On the native route all
150 jokers give identical pairs on variant a, and Python v2 equals native v2 on member A for every joker. Nothing was
skipped. One pair (Turtle Bean, variant b) does not exercise the discard draws (see "Not exercised").

## Files

- `stone_sweep.py`: the sweep (usage in its docstring).
- `stone_sweep_result.json`: the merged result. `python_route` and `native_route` each hold `meta`, `summary` and
  `results`. `results[joker][variant]` gives `real_identical`, `real_keys`, `probe_diff_keys`, `probe_diff` (per B
  base: the differing keys and flat indices), `facts` and `probe_facts` (board, phase, Stone counts, scores on,
  discard trials ran), `bases_compared`, `bases_skipped`, `exercised` and `not_exercised_because`, or `status: skip`
  with `reason`.
- `tests/test_shop09_stone_sweep.py`: by default a fast subset in-process (Vampire, Midas Mask, DNA, Sixth Sense,
  Raised Fist, Blueprint, Pareidolia, Joker; every variant, every base). `SHOP09_STONE_SWEEP_FULL=1` runs all 150
  jokers on 6 workers (`SHOP09_STONE_SWEEP_WORKERS`). The native test skips without `balatro_native`.

## Joker source and count

150 jokers: the `j_` keys with `set == "Joker"` in the jackdaw wheel's `jackdaw/engine/data/centers.json` (official
0.2.3 wheel in `~/jru/venvs/py-rust023`; the scoreapi wheel in the native venv gives the same list). The list equals
the `key: "j_..."` entries of the vendored `native/third_party/jackdaw/crates/jackdaw-data/src/generated.rs` (150;
`meta.wheel_equals_vendored = true` on both routes). The audit's section F counts the same 150.

## What a pair is

- Deals: prefix `S9W`, deals 909850-909899. The brief's 909800-909899 range is partly used: tests/test_shop09_native.py
  uses 909800-909811, 909820, 909830, 909831 and 909840 (with prefix S9H), so the sweep uses 909850-909899.
  The chosen deals: 909850 for a1, a, b_many, c, d (the first deal with no Stone or face-down card in hand and, after
  one play, discard trials running); 909851 for b (the first deal where the Vampire probe sees one draw-pile Stone).
- Setup: Small Blind, no boss, no face-down card, no Amber Acorn, gates F and J off. The steps run first (Select, and
  one PlayHand except in a1), then the jokers are debug-added, so the board is exactly the variant's board and no
  blind-select effect runs. On the native route the adds run on the companion Python route and its snapshot is
  injected (`NatRoute._sync`); the native snapshot's board is checked against the intended board for every joker.
- Members: `shop09_support.member` (reset, prefix, snapshot edit, `replace_state`, the stack's refresh, table
  generator at `TABLE_SEED`). Both members set the public blind target `blind.chips` to 10,000. Without that the
  menus clip at 3x the remaining need, and the discard trials stop when the best play already beats the blind. In the
  first trial both effects hid the Vampire leak.
- A: the target card turns Stone and keeps its own base. B: the same card with another base, copied from a plain
  card with `shop09_support.rebase`. For the hand variants and b, B runs once for each of 13 bases: every rank 2 to Ace
  once, with the suits cycling, so all 13 ranks, all 4 suits and the face cards appear. A base equal to A's is skipped
  (591 such skips in all, recorded per pair). One base had no donor card (Turtle Bean b, 10 of Hearts). For b_many each
  Stone gets the plain card with the largest nominal-chip difference, because rank 10 and King both give 10 chips and
  hid the Vampire read in the first trial.

| Variant | Stone | Board | Steps |
|---|---|---|---|
| a1 | hand[0] of the mixed hand | J | Select only (first hand: DNA, Sixth Sense) |
| a | hand[0] | J | Select, one PlayHand |
| b | one plain draw-pile card, none in hand | J | Select, one PlayHand |
| b_many | every second plain draw-pile card (22 with an 8-card hand; 21 for Juggler and Troubadour, 19 for Turtle Bean), none in hand | J | Select, one PlayHand |
| c | hand[0] | J, Pareidolia | Select, one PlayHand |
| d | hand[0] | Blueprint, J | Select, one PlayHand |

For J = Pareidolia, variant c has two Pareidolias. For J = Blueprint, variant d has two Blueprints.

Each pair is compared twice on obs v2 (`shop09_support.diff`: every observation key, the action table, the mask):
- **Real run**: as frozen. It must be identical for every joker.
- **Probe run**: `public_view.STONE_SUPPRESS = frozenset()` (the only patch, restored after each pair). For a joker
  outside the set, the probe and the real run are the same computation, because the gate is off for that joker either
  way. So for those 148 jokers the real-run identity, with scores on, is the leak test. The probe adds information only
  for Vampire and Midas Mask, where it is the positive control.

**Exercised.** A pair counts as exercised only if all of these hold:
- the phase is selecting_hand;
- the board equals the intended board;
- the Stone counts match the variant;
- the score channels are on: the play menu, or `hand_summary[46]` when a 13-card hand leaves the play menu empty. For
  Vampire and Midas Mask this is read from the probe run;
- for b and b_many, the discard trials ran (`menu_discard_ratio` nonzero).

## Results

Python route (official jackdaw 0.2.3 wheel), 150 jokers x 6 variants = 900 pairs:

| | Count |
|---|---|
| Pairs run | 900 (no skips) |
| Pairs exercised | 899 |
| Jokers with an identical real-run pair on every variant | 150 of 150 |
| Real-run pairs that differ | 0 |
| Probe-sensitive jokers | 2: j_vampire, j_midas_mask |
| Subset of {Vampire, Midas Mask} | yes |
| Variant b or b_many probe differences outside the discard keys | none |

Positive control (probe-run differing keys; bases that differ out of bases compared):

| Joker | a1 | a | b | b_many | c | d |
|---|---|---|---|---|---|---|
| Vampire | hand_summary, menu, menu_high (9/12) | + menu_discard_ratio (9/12) | menu_discard_ratio (12/13) | menu_discard_ratio (1/1) | as a (9/12) | as a (9/12) |
| Midas Mask | none | none | none | none | hand_summary, menu, menu_discard_ratio, menu_high (9/12) | none |

- Midas Mask differs only with Pareidolia (variant c), as the audit says (B1: without Pareidolia a Stone is not a
  face). Variant d has no Pareidolia either, so it says nothing about Blueprint copying Midas.
- The three Vampire bases that do not differ in a, a1, c and d are the ones with A's nominal. In a, c and d, A is the
  10 of Hearts, and Jack, Queen and King go undetected. In a1, A is the King of Spades, and 10, Jack and Queen go
  undetected. All of them give 10 chips and make no new hand type. Under b and b_many every Vampire difference is in
  `menu_discard_ratio`, a discard-draw key. With the 10,000 target no trial beats the blind, so `menu_discard` (the hit rate) is
  always zero and `menu_discard_ratio` carries the whole discard signal.
- The real run is identical for both set members on every variant: the gate turns their score channels off.

Native route (module built at 718fa86, scoreapi wheel 0.2.3+scoreapi.597d581), variant a, 150 jokers:

| | Count |
|---|---|
| Pairs run / exercised | 150 / 150 (no skips) |
| Real-run pairs that differ | 0 |
| Native board differs from the intended board after add-then-sync | 0 |
| Python v2 differs from native v2 on member A | 0 |

The Python half of the parity check is the companion Python route in the native venv, which runs the scoreapi wheel,
not the official 0.2.3 wheel. The official-wheel route is the Python sweep above.

### Not exercised

- **Turtle Bean, variant b (deal 909851).** Measured: `menu_discard_ratio` and `menu` are all zero on member A, so no
  discard draw reaches the observation. Turtle Bean gives a 13-card hand, and its action table holds 218 PlayHand and
  218 Discard subsets. None of the PlayHand subsets is a scored candidate (checked). That none of the Discard subsets is
  a keep-set discard is inferred from the zero ratio, not checked slot by slot. The pair is identical but vacuous for the
  draws. Turtle Bean's draws are exercised in b_many (deal 909850). The pytest lists this one pair in
  `KNOWN_UNEXERCISED`; any other unexercised pair fails it.
- **Variant b for jokers that change the discard seed.** The b deal was chosen so the Vampire probe sees the single
  Stone, but the seed (`public_view.state_seed_v2`) reads the hand's public keys, the pool size and the hands and
  discards left. Five jokers change those when added (compared with j_joker on deal 909851): Drunkard (discards 5),
  Merry Andy (discards 7), Juggler (9-card hand), Troubadour (10-card hand) and Turtle Bean (13-card hand). For them b
  may never draw the Stone, so their identical b pairs may be vacuous; their draw-path evidence is b_many.

## Commands (Mac, scratch copy `~/jru/shop09_work/sweep`, rsync of the worktree without .git and runs)

`scripts/machine.py` read 15 physical cores and 7.7 GB available, recommending 8 workers. The sweep used 6.
Times are SGT (UTC+8); the UTC stamps are in `~/jru/shop09_work/sweep/out/STATUS`.

```
cd ~/jru/shop09_work/sweep; export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
~/jru/venvs/py-rust023/bin/python -I notes/decisions/rust_port/shop09/build/stone_sweep.py --route py --workers 6 --out out/sweep_py.json
~/jru/shop09_work/clean3/venv/bin/python -I -B notes/decisions/rust_port/shop09/build/stone_sweep.py --route nat --workers 6 --out out/sweep_nat.json
~/jru/venvs/py-rust023/bin/python -I notes/decisions/rust_port/shop09/build/stone_sweep.py --merge out/sweep_py.json out/sweep_nat.json --out out/stone_sweep_result.json
~/jru/shop09_work/clean3/venv/bin/python -B -m pytest -q -p no:cacheprovider tests/test_shop09_stone_sweep.py
~/jru/venvs/py-rust023/bin/python -m pytest -q -p no:cacheprovider tests/test_shop09_stone_sweep.py
SHOP09_STONE_SWEEP_FULL=1 <both venvs> -m pytest -q -p no:cacheprovider tests/test_shop09_stone_sweep.py
```

| Step | Start-end (SGT) | Result |
|---|---|---|
| Python sweep | 15:18:04-15:25:33 | PASS, 449 s |
| Native sweep | 15:25:33-15:25:46 | PASS, 13 s |
| Merge | 15:25:46 | python_pass, native_pass true; the v2 digests match |
| pytest subset, native venv | 15:25:46-15:26:19 | 6 passed, 32 s |
| pytest subset, py-rust023 venv | 15:26:19-15:28:14 | 5 passed, 1 skipped (native test, no module), 114 s |
| pytest full (SHOP09_STONE_SWEEP_FULL=1), py-rust023 venv | 15:28:23-15:35:54 | 5 passed, 1 skipped (native), 451 s |
| pytest full, native venv, `-k native` | 15:35:54-15:36:07 | 1 passed, 13 s |

An earlier run of the same chain (r1, 15:09:37-15:17:53 SGT, output in `out_r1/`) gave the same verdict. It reported 4
pairs as not exercised, and 3 of those were wrong: Juggler and Troubadour b_many (the expected Stone count was taken
from a board without the joker, but a hand-size joker draws a card when added) and Turtle Bean b_many (the scores-on
test read only the play menu). Both checks were corrected before r2. The comparisons themselves did not change.

## What the sweep does not cover

- **Boards:** single jokers, J with Pareidolia, and Blueprint with J only. Audit row B3 (a Blueprint copy of
  Vampire or Midas Mask is inert) is not tested: the original is always on the board, and the gate catches it. Not covered: other pairs or larger
  boards, Brainstorm (the audit's B3 argument covers it), and Midas Mask with Pareidolia through the discard draws
  (b has no Pareidolia; H1 fixture `L5_stone_midas_pareidolia_discard_trial` covers that case).
- **States:** one deal per variant, a Small Blind in ante 1, plain cards except the Stones, one Stone in hand (no
  multi-Stone or all-Stone hands; H1 covers those), no editions, seals or bonus on the Stone, no boss blind, no joker
  state built up by play (for example Vampire's grown mult, Hiker's bonus), jokers added after the play so blind-select
  effects never ran, and an artificial blind target of 10,000.
- **Preview scope:** the single-PlayHand previews and the discard trials of one observation. Not covered: LH search
  nodes and any multi-step preview, which re-enter `sort_hand` and the discard-context jokers (audit section 4).
- **Shop and packs:** not covered. Stones in pack or shop rows are covered by H1 and the extra fixtures, not here.
- **Probe:** it removes only the Stone gate. A leak through another path that the gate does not guard would show as a
  real-run difference. None appeared, but the sweep only sees what these states reach.
- **Native route:** variant a only. It has no probe, because the native set is a Rust constant
  (`public.rs` `STONE_SUPPRESS`), equal to the Python set.
