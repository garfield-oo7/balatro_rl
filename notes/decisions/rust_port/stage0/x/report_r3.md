# Stage 0 item (x), round 3: the 8 context readers on `BoardSequence` (PROTOTYPE)

9 Nov 2026, Opus 5.5 helper (brief `../helper_brief_x3.md`), closing the reader audit's "Note (BS gap)"
(`../readers/report.md`). The helper's harness refused the report write; the coordinator saved this text (lightly
condensed, every number and line kept). Prototype, not a stage gate. Engines `py-42404f6` (frozen checkout's project code)
and `py-rust023`; Rust lines cite `v0.2.3`. Walk seeds 700103-700107 only (first shop state); `SEQ` seeds `seed_base + k`.
One core (`taskset -c 5`), one process at a time. Coordinator spot-check: `out/tally_r3_n16.txt` "105 boards: 15120 hands,
5040 round ends, 1680 samples / all equal", route L counter 1,440.

## Verdict

- All 8 readers (Stencil, Swashbuckler, Abstract, Blueprint/Brainstorm, Throwback, Fortune Teller, Loyalty Card, Card
  Sharp) are **exact on `BoardSequence`**: 21 boards x 5 seeds = 105 boards, 15,120 hands, 5,040 round ends, 1,680
  samples at N = 16. Winners, totals, mutations, RNG, payouts, dollars, means all equal (`out/tally_r3_n16.txt`).
- Every reader fires: each board's Python totals differ from its control on 144/144 hands per seed (Card Sharp 106-119);
  Loyalty's one-early and one-late boards change 0/144 against the empty board (`out/fire_r3_n16.txt`).
- One new route (L, Loyalty's `loyalty_remaining`), with a failing control. Per-frame joker values need no route.
- Rounds 1 and 2 reproduce: Rust logs byte-identical apart from timing.
- **No case without an exact route. No owner question.**

## Commands (from `stage0/x/`)

```bash
taskset -c 5 ./run_batch.sh 16 r3 > out/batch_r3_n16.txt     # out/n16/seq<seed>_r3.{jsonl,py.log,rs.log}
python3 -I tally_r3.py out/n16/seq7001*_r3.rs.log            # -> out/tally_r3_n16.txt
python3 -I fire_r3.py /tmp/jru/x_out/r3/seq7001*_r3.jsonl    # -> out/fire_r3_n16.txt (unzipped dumps)
S0X_CONTROL=<c> taskset -c 5 ~/.cache/jdvenvs/py-rust023/bin/python -I seq_rs.py <seq700103_r3.jsonl>
    # c = no_loyalty_reset | py_raw_jokers | stale_perframe -> out/controls_r3_n16.txt (+ probe stencil2_full)
taskset -c 5 ./run_batch.sh 16; taskset -c 5 ./run_batch.sh 16 r2    # reproduction of rounds 1-2
```

Dumps gzipped in `out/n16/*_r3.jsonl.gz` (about 1 MB each); uncompressed in `/tmp/jru/x_out/r3/`. Changed: `seq_py.py`
(variant `r3`, `J3()`, boards, `ex_jokers`, probe `stencil2_full`), `rust_board_sequence.py` (route L, probe
`stale_perframe`), `seq_rs.py` (control `py_raw_jokers`), `run_batch.sh` (`r3` list). New: `fire_r3.py`, `tally_r3.py`.

## Variant and boards

Variant `r3` leaves the pool unedited; before `Valuation` it sets `raw["skips"] = 3` and
`raw["consumable_usage_total"] = {"tarot": 2, "planet": 0, "all": 2}`. Every joker is built by `J3()` = `J()` +
`set_cost()` (real sell values). Walk states hold `hands_played` 3, so Loyalty's `hands_played_at_create` is -2 (fires),
HP - 4 (a hand early) or HP - 6 (a hand late).

| Board | Jokers | Control |
|---|---|---|
| `stencil` | Stencil (X5) | `r3_empty` |
| `swash_egg` | Swashbuckler, Egg, Joker | `swash_ctrl` (Egg, Joker) |
| `swash_gift` | Swashbuckler, Gift Card, Egg | `gift_ctrl` (Gift Card, Egg) |
| `abstract` | Abstract, Gros Michel | `abstract_ctrl` (Gros Michel) |
| `stencil_gros` | Stencil, Gros Michel, Joker | `stencil_gros_ctrl` |
| `throwback` | Throwback (X1.75) | `r3_empty` |
| `fortune` | Fortune Teller (+2) | `r3_empty` |
| `loyalty_fires`, `loyalty_early`, `loyalty_late` | Loyalty Card | `r3_empty` |
| `card_sharp` | Card Sharp | `r3_empty` |
| `combined` | Stencil, Swashbuckler, Throwback, Fortune Teller, Loyalty (fires) | `r3_empty` |
| `bp_bs` | Stencil, Blueprint (copies Card Sharp), Card Sharp, Brainstorm (copies Stencil) | `bp_bs_ctrl` (Eggs for the copiers) |
| `bp_stencil` | Blueprint, Stencil, Brainstorm (copies Blueprint -> Stencil) | `bp_stencil_ctrl` |

Gros Michel died at a round end in 38 of 80 samples per Gros Michel board, so Abstract's count and Stencil's empty slots
change inside those sequences. On `combined` the 5 jokers fill the slots (Stencil X1 in both); Stencil's firing proof
comes from `stencil`, `stencil_gros` and the copy boards.

## What each engine reads across the sequence

- **Throwback, Fortune Teller.** Python reads `skips` and `consumable_usage_tarot` from the frozen view
  (`scoring.py:483-494`); Rust reads `gs.skips` (`cards.rs:318, 326-328`) and `consumeable_usage.totals["tarot"]`
  (`joker/batch_e.rs:82-89`) from the board rebuilt from the frozen snapshot before each play. No sequence play skips or
  uses a Tarot: X1.75 and +2 on every hand.
- **Stencil, Abstract.** Both count the current joker list (Python `scoring.py:462-464`, `jokers.py:996-1002, 1112-1127`;
  Rust `cards.rs:304-307, 333`, `batch_b.rs:92-95, 128-131`); both drop Gros Michel when its roll removes it. On
  `stencil_gros` Stencil goes X3 -> X4 after Gros Michel dies.
- **Swashbuckler with growing sell values.** Python sums other jokers' `sell_cost`, skipping debuffed (`jokers.py:1987-1998`);
  Rust stores the sum in `ability.mult` every frame (`cards.rs:334-342`), read at `batch_b.rs:180-184`. Egg +3 sell value
  per round end with `set_cost` in both (Python `jokers.py:2414-2427`, `game.py:2023`; Rust `batch_d.rs:715-726`); Gift Card
  +1 to every joker. Measured mult on round 0/1/2 first hands: 3/6/9 (`swash_egg`), 5/10/15 (`swash_gift`); equal at every
  checkpoint. No debuffed joker here (Small Blind); the debuff difference is in `../readers/report.md`.
- **Loyalty Card is frozen in both engines.** Python reads run `hands_played` from the view (`scoring.py:483`,
  `jokers.py:1206-1223`); neither `BoardSequence._game_state` (`pure_score.py:308-312`) nor `Valuation._view`
  (`scripted_shop.py:185-191`) overrides it. Rust increments `gs.hands_played` in `AfterPlay` (`event.rs:226-230`) but the
  board is rebuilt from the frozen snapshot each play and `hands_played` is not carried. So Loyalty fires on all 9 plays or
  none (`loyalty_fires` 144/144; early/late 0/144). Live play fires once every 6 hands: a property of 42404f6's
  `BoardSequence` the port keeps.
- **Card Sharp: neither engine resets counts at sequence round ends.** Both raise `played`/`played_this_round` before
  jokers score (Python `scoring.py:229`, `hand_levels.py:86-90`; Rust `scoring.rs:230-238`). Python's `end_round`
  (`pure_score.py:340-355`) never calls `reset_round_counts`; Rust resets only in `new_round_body` (`flow.rs:89-97`), never
  reached on the board. Counts grow across all three rounds from the shop state's values (700103: Pair 2, Straight 1;
  after plays Pair 3, Straight 2, Pair 4, then Pair 5 on round 1's first hand). Both agree; `levels_after` checks the counts
  every hand.
- **Blueprint, Brainstorm.** Both copy by position (Python `jokers.py:1457-1495`; Rust `joker/mod.rs:296-322`). `bp_bs` and
  `bp_stencil` exact.

## Route L and per-frame joker values

- **Route L** (control `no_loyalty_reset`). Rust's Loyalty writes `loyalty_remaining` every play (`joker/mod.rs:389-399`,
  as `card.lua:3632-3652`); Python never writes it (seeded by `set_ability` with `every`, `card.py:291`, stays 5). The
  carried Loyalty gets its pre-play value back. Only the snapshot reads the field (`snapshot.rs:341, 395`). Fired 1,440
  times (early/late boards, Rust writes 0 and 4). Control: mutations 0/144, round jokers 0/48 on `loyalty_early`,
  `loyalty_late`. Reproducer: 700103 `loyalty_early`, k = 0, hand 0, joker 0: Python 5, Rust 0.
- **Per-frame values: no route; compared in the converter's form.** Rust's `update_cards` writes Stencil/Throwback `x_mult`
  and Swashbuckler `mult` after every event (`cards.rs:300-345`, as `Card:update`, `card.lua:4176-4248`); Python computes
  them inside the handler and never stores them. `seq_py.ex_jokers` exports Python's jokers through `convert._per_frame`
  (the form the converter writes); Rust's carried values equal it at every checkpoint. Control `py_raw_jokers` (bare
  export): mutations 0/144, round jokers 0/48 on all 10 per-frame boards; reproducer 700103 `stencil`, k = 0, hand 0,
  `x_mult` Python 1, Rust 5. Probe `stale_perframe` (bare values on the board): all 21 boards equal, because
  `Game.from_dict` runs `update_cards` first (`game.rs:248`); expected to pass, not a negative control.
- **Stencil gate** (probe `stencil2_full`). Rust's Stencil handler fires only with an empty slot (`batch_b.rs:92-95`, as
  `card.lua:3966-3972`); Python's when X > 1 (`jokers.py:1126`). With two Stencils in five slots each X is 2; Rust's shared
  rule (`joker/mod.rs:328-332, 363`) pays any `x_mult > 1`, so both pay X2. 700103: 144/144 hands, 48/48 round ends, 16/16
  samples equal (`out/controls_r3_n16.txt`).

## Controls

| Route or check | Control | Without it | With it |
|---|---|---|---|
| L: `loyalty_remaining` | `no_loyalty_reset` | mutations 0/144, round jokers 0/48 | all equal |
| Per-frame values in converter form | `py_raw_jokers` | mutations 0/144, round jokers 0/48 on 10 boards | all equal |
| Per-frame values not inputs | probe `stale_perframe` | all equal (expected) | all equal |
| Two Stencils, full slots | probe `stencil2_full` | all equal (expected) | - |
| Each reader fires | its control board | 144/144 per seed (Card Sharp 106-119) | - |
| Loyalty timing | early, late | 0/144 vs `r3_empty` | - |

## Round 1-2 reproduction

Committed `out/n16/*.log` copied to `/tmp/jru/x_out/r3_baseline/`, then `run_batch.sh 16` and `run_batch.sh 16 r2` rerun
with round 3 code: 22 logs identical once timing is stripped (each `.rs.log` differs only on its `samples ... s/sample`
line). Python dumps equal the committed `.jsonl.gz` on every board line apart from `py_seconds` (round 1 line 1 also by
round 2's `frozen` key). Original logs restored in `out/n16/`.

## Limits

No sequence board with a debuffed joker (see `../readers/report.md`); not built: a Negative joker, Blueprint copying
Loyalty, Swashbuckler next to a joker removed mid-sequence. Loyalty and Card Sharp differ from the live game in both
engines (a modelling note for shop stage 2, not a port difference; the port keeps 42404f6's numbers). Cost 0.12-0.20 s per
sample on the prototype.
