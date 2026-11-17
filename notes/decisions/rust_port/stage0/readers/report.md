# Stage 0 (iv): frozen-field reader audit (PROTOTYPE)

Prototype, 9 Nov 2026, Opus 5.5 helper (brief `../helper_brief_readers.md`); the helper's harness refused the report
write, so the coordinator saved this text. It answers council round 1, Opus objection 2 (BLOCKING: no reader audit) and
objection 3 (8 Tarot kinds not run durably). Nothing here passes a later stage's gate. Walk seeds 700103-700108 only,
one core (`taskset -c 3`, `OMP_NUM_THREADS=1`), one process at a time. Coordinator spot-check: `out/dv_batch.txt` totals
(38,605 / 34,972 / 42,000 equal), `out/sb_batch.txt` (35 exact + 2 mismatch boards per run, the Bull boards).

## Results

- **Shop C stage 1, pad route:** 222 boards, 29,563 combos, 29,521 equal. All 42 differences are the admitted
  `dollar_buffer` rule fix (Bull with a Gold seal played); each equals Python with the seal removed.
- **Lookahead, swap route:** 2,754/2,754 combos equal. **Discard menu, swap + low:** 2,739/2,739.
- **8 more Tarot kinds on `deck_value`:** 115,577/115,577 combos on 26,432 boards; 15 of 15 valued kinds now run.
- **Debuffed jokers (new difference):** Joker Stencil and Swashbuckler. 42404f6 leaves debuffed jokers out of both
  counts; vanilla Lua and Rust count them. 22/22 combos differ per case; Rust equals a Lua-rule patch of 42404f6 on all.
  Rule-fix candidate with Lua lines, reachable only through Crimson Heart on the live-blind callers.
- **Fortune Teller on `deck_value` (Stage 3 trap):** not a measured difference. Python's after-Tarot view keeps the
  pre-Tarot Tarot count; a Rust `UseConsumable` build of the after-Tarot board would read one more.
- **Opus's round-1 Swashbuckler boards proved nothing:** `create_joker` leaves `sell_cost` 0. With `set_cost()`,
  Swashbuckler fires 799/799 and is exact.

## Commands (from `notes/decisions/rust_port/stage0/readers/`)

```bash
./run_dv.sh 700103 700104 700105   # 8 Tarots: dv_py.py (TAROTS replaced), then dv_rs.py -> out/dv_batch.txt
./run_sb.sh 700103 700104 700105   # shop C stage 1: sb_py.py / sb_rs.py, full + thin, 32 samples -> out/sb_batch.txt
./run_swap.sh                      # lookahead + discard menu (swap_py/swap_rs), then the debuff fixture -> out/swap_batch.txt
taskset -c 3 ~/.cache/jdvenvs/py-rust023/bin/python -I bull_gate_all.py out/sb7001*_*.jsonl > out/bull_gate_all.txt
python3 fire_check.py out/sb7001*_*.jsonl > out/fire_check.txt   # did each reader change Python's totals?
```

Source hashes of the copied scripts: `out/copied_from.sha256`; this folder's scripts: `out/readers_files.sha256`.

## The audit table

Sources: 42404f6 `jackdaw/engine/jokers.py` in `py-42404f6` (line = the handler's `@register`); Rust
`git show v0.2.3:crates/jackdaw-core/src/...` (`cards.rs` lines are in `update_cards` 253-346, run on load `game.rs:248`
and after every event `game.rs:317`); frozen view `pre-rust-port/scripts/pure_score.py:136-156` (`scoring_view`) and
`scripted_shop.py:185-191` (`Valuation._view`: `hands_left = hands - 1`, `discards_left` from `round_resets`,
`discards_used = 0`); 42404f6 builds its `GameSnapshot` at `scoring.py:470-495`.

Callers: **C1** shop C stage 1 (pad); **LA** lookahead nodes (swap); **DM** discard menu (swap + low); **BS**
`BoardSequence`; **DV** `deck_value` (C3). `hand_pool` is exact by argument wherever C1 is (`hand_pool.py:30-40` is
Valuation's loop body on the same view and `NOPEEK` seed; Opus objection 9). DV scores on `base._view(...)`
(`deck_value.py:143`) and `dv_rs.py` builds its board like `board.shop_board`, so for every reader that does not depend
on the cards DV equals C1 by argument.

### Class A: composition tallies (derived from the board's cards; pad or swap rebuilds them)

| Reader | Field | 42404f6 | Rust 0.2.3 | C1 | LA | DM | BS | DV |
|---|---|---|---|---|---|---|---|---|
| Blue Joker | `deck_cards_remaining` | 1034 | `joker/batch_b.rs:140-143` | iii + here | iv 2,638 + here 2,754 | iv 2,587 + here 2,739 | x round 2 | deckvalue 134,892 + here 115,577 |
| Erosion | `starting_deck_size - playing_cards_count` | 1044 | `batch_b.rs:153-157`, `api.rs:192-198` | pad (`starting_deck_size` + pads) | iv + here | iv + here | x round 2 | deckvalue + here |
| Stone Joker | `stone_tally` | 1056 | `batch_b.rs:160-163`, `cards.rs:332` | iii + here | iv + here | iv + here | x round 2 | enhanced pads; frozen-count class (owner question) |
| Steel Joker | `steel_tally` | 1066 | `batch_b.rs:122-125`, `cards.rs:330` | iii + here | iv + here | iv + here | x round 2 | same class |
| Driver's License | `enhanced_card_count >= 16` | 1086 | `batch_b.rs:192-195`, `cards.rs:329` | iii + here | iv + here | iv + here | x round 2 | enhanced pads |
| Cloud 9 | `nine_tally` (dollars only) | 2502 | `cards.rs:331` | not a scoring reader | none | none | x round 2 (payout, shattered 9) | none |

### Class B: round counters and money (scalars set by the route)

| Reader | Field | 42404f6 | Rust | C1 | LA | DM | BS | DV |
|---|---|---|---|---|---|---|---|---|
| Acrobat | `hands_left == 0` | 1006 | `batch_b.rs:173-176` | iii + here | iv + here (live + 1) | iv + here (live) | x r1 `counters` | as C1 |
| Dusk | `hands_left == 0` | 946 | `batch_c.rs:430-433` | as Acrobat | as Acrobat | as Acrobat | x r1 | as C1 |
| Banner | `discards_left` | 1024 | `batch_b.rs:98-102` | iii + here | iv + here | iv + here | x r1 | as C1 |
| Mystic Summit | `discards_left == d_remaining` | 1014 | `batch_b.rs:104-108` | iii + here | iv + here | iv + here | x r1 | as C1 |
| Bull | `money` | 1076 | `batch_b.rs:167-170`, `dollars_with_buffer` `:72-76` | rule fix `dollar_buffer`: 42 here, all Gold seal, all equal with the seal off | iv + here | iv + here | x r1 7/7 | as C1 |
| Bootstraps | `money // dollars` | 1186 | `batch_b.rs:199-205` (plan cites 165-169; Opus objection 4) | iii `money_bull`, same rule fix | by argument (same scalar as Bull) | iv + here `bootstraps+matador` 170/170 | x r1 | as C1 |

### Class C: joker-area values (from the board's own jokers and `joker_slots`)

| Reader | Field | 42404f6 | Rust | C1 | LA | DM | BS | DV |
|---|---|---|---|---|---|---|---|---|
| Joker Stencil | `joker_slots - joker_count + Stencils` | 1112 (skips debuffed, 1119-1125) | `batch_b.rs:92-96`, `cards.rs:333` (counts all) | here: `rd_stencil`, `rd_stencil2_neg`, `rd_full_slots`, `rx_blueprint_stencil`, `rx_combo_ctx`; fires 799/799 | here 169 + 173 | here 122 + 153 | **untested (see note)** | argument |
| Swashbuckler | other jokers' `sell_cost` | 1987 (skips debuffed, 1995) | `batch_b.rs:180-183`, `cards.rs:334-342` | here: `rd_swash_abstract`, `rx_swash_sell` (799/799 vs control), `rd_full_slots` | here 153 + 173 | here 123 + 153 | **untested** | argument |
| Abstract Joker | `joker_count` | 996 (`scoring.py:448-450`) | `batch_b.rs:128-131`, `api.rs:221-227` | here | here | here | **untested** | argument |
| Blueprint / Brainstorm | position in the joker list | 1457 / 1478 | `joker/mod.rs:299-310` | here `rx_blueprint_stencil` | here 200 | here 161 | **untested** | argument |

The two Stencil formulas agree whenever the joker area holds only Joker-set cards (Python counts Joker-set cards; Rust
uses `areas.jokers().len()`); 42404f6 never puts another card there.

### Class D: scalars every route copies from `game`, `current_round` and `hands`

| Reader | Field | 42404f6 | Rust | C1 | LA | DM | BS | DV |
|---|---|---|---|---|---|---|---|---|
| Throwback | `skips` | 1894 | `batch_e.rs:250-252`, `cards.rs:326-328` | here (skips 3): 799/799 vs control | here 174 + 173 | here 115 + 153 | **untested** | argument |
| Fortune Teller | `consumable_usage_tarot` | 1198 | `batch_e.rs:82-89` | here (usage 2): 799/799 | here | here | **untested** | Stage 3 note |
| Loyalty Card | `hands_played` vs `hands_played_at_create` | 1206 | `joker/mod.rs:389-400` | here: fires 799/799; one-early and one-late controls 0/799 | here 160 | here 126 | **untested** | argument |
| The Idol | `current_round.idol_card` | 896 | `batch_c.rs:207-212` | here `rx_idol_ancient` 446/799 changed | here 176 | here 145 | frozen by BS (`pure_score.py:152-154`); x r1 | argument |
| Ancient Joker | `current_round.ancient_card` | 773 | `batch_c.rs:324-328` | as Idol | as Idol | as Idol | as Idol | as Idol |
| Supernova | `hands[h].played` | 637 | `batch_b.rs:134-138` | here (levels edited) | here 164 | here 122 | x r1 `levels_scaling` | argument |
| Card Sharp | `played_this_round > 1` | 649 | `batch_b.rs:146-150` | here 487/799 changed vs control | here | here | **untested** | argument |
| Obelisk | `hands[*].played` | 1827 | `batch_b.rs:459-` | here (`x_mult` 2) | here | here | x r1 `levels_scaling` | argument |
| Chance jokers, Lucky | `probabilities_normal` | 767, 2479, 1307, 1323, 2108 | see (i) | (i) 476/476; G22 for 8 Ball | iv + here | iv + here | x r1 | (i) route |

### Class E: context readers that never change a hand's total

| Reader | Field | 42404f6 | Rust | What it changes | Where it matters |
|---|---|---|---|---|---|
| DNA | `hands_played == 0` | 2037 | `batch_d.rs:333` | copies a card into the deck | BS |
| Sixth Sense | `hands_played == 0` | 2167 | `batch_d.rs:389` | destroys the 6, creates a Spectral | BS (x round 2) |
| Trading Card | `discards_used` | 1363 | `batch_d.rs:606` | on discard | no scored caller discards |
| Burnt Joker | `discards_used` | 2608 | `batch_d.rs:546` | on discard: levels a hand | none |
| Mail-In Rebate | `mail_card_id` | 1350 | `batch_d.rs:588` | on discard: money | none |
| Castle | `castle_card_suit` | 2525 | `batch_d.rs:625` | on discard: stored chips | none |
| Vagabond | `money <= 4` | 2117 | `batch_b.rs:323` | creates a Tarot | BS |
| Hallucination | consumable count/slots, ante | 2187 | `batch_e.rs:55` | rolls when a pack opens | none |
| Riff-raff, Ceremonial Dagger | joker count/slots, position | 2058, 1929 | `batch_d.rs:192` | at blind set | BS round end |
| Gros Michel, Cavendish | `probabilities_normal` | 2231, 2255 | - | end-of-round destroy rolls | BS |
| Mr. Bones | `chips`, `hands_left` (`scoring.py:576-580, 1001-1005`) | - | - | the save at round end | x audit (`blind.chips` readers) |

**Note (BS gap).** x round 2's brief named only Blue, Steel, Stone, Erosion and Driver's License. Stencil, Swashbuckler,
Abstract, Blueprint/Brainstorm, Throwback, Fortune Teller, Loyalty Card and Card Sharp are covered by neither x round 1
nor round 2. BS replaces `jokers`, `dollars` and `hands_left` on `self.gs` (`pure_score.py:308-312`); these readers are
exact on BS only if x's board carries `skips`, `consumable_usage_total`, `hands_played` and joker sell costs. Routed to a
small x round 3 (coordinator).

## Tests run here

### Shop C stage 1 (`sb_py.py` / `sb_rs.py`)

All of `iii`'s boards, plus Opus's five `rd_*` boards verbatim; `rx_fortune_teller`; three Loyalty boards (fires, a hand
early, a hand late); `rx_idol_ancient`, `rx_blueprint_stencil`; `rx_swash_sell` and its control, a Throwback control;
`rx_combo_ctx` (Stencil, Throwback, Fortune Teller, Bull, Blue); Supernova + Card Sharp + Obelisk on edited levels plus
control. Base edits: `raw["skips"] = 3`, Tarot usage 2. `J()` now calls `set_cost()`. Seeds 700103-700105, `full` and
`thin`, 32 samples.

| Seed / variant | Boards | Combos | Equal | Differences |
|---|---|---|---|---|
| 700103 full | 37 | 4,329 | 4,329 | 0 |
| 700103 thin | 37 | 4,810 | 4,804 | 6 |
| 700104 full | 37 | 5,624 | 5,622 | 2 |
| 700104 thin | 37 | 4,884 | 4,880 | 4 |
| 700105 full | 37 | 5,439 | 5,421 | 18 |
| 700105 thin | 37 | 4,477 | 4,465 | 12 |
| **Total** | **222** | **29,563** | **29,521** | **42** |

Every difference is on `money_bull` or `rx_combo_ctx`, class `j_bull / gold_seal`; with the seal off 42/42 equal Python
(`out/bull_gate_all.txt`). Firing check (`out/fire_check.txt`, share of combos whose Python total changed vs control):
Stencil, Swashbuckler, Throwback, Fortune Teller, Loyalty, Blueprint + Stencil 799/799 each; Loyalty's early and late
controls 0/799; Idol + Ancient 446/799; Card Sharp 487/799.

### Lookahead and discard menu (`swap_py.py` / `swap_rs.py`)

The iv groups plus 8: Stencil x2 + Joker; Swashbuckler + Abstract + Egg; Throwback + Fortune Teller; Loyalty set to fire;
Supernova + Card Sharp + Obelisk; Idol + Ancient; Blueprint + Stencil + Brainstorm; Stencil, Swashbuckler, Throwback,
Fortune Teller, Loyalty, Bull and Abstract together. Every state also gets skips 3, Tarot usage 2, real sell values.
Walks 700103-700108, 82 states per mode. Lookahead 2,754/2,754 (16 groups, `out/swap_look.rs.txt`); discard menu
2,739/2,739 (18 groups, `out/swap_disc.rs.txt`). The new readers fire by construction.

## Stencil and Swashbuckler with a debuffed joker (`debuff_py.py` / `debuff_rs.py`)

6 live `selecting_hand` states (walks 700103-700105, no live jokers), 6 cases each; joker debuff flags set directly
(kept by the converter, asserted, and by Rust `from_dict`); lookahead swap board with the node set to the live hand.
Python scores each combo twice: 42404f6 as is, and with the two handlers patched to the Lua rule.

| Case | Combos | Rust == 42404f6 | Rust == Lua patch | Rust derived value |
|---|---|---|---|---|
| two Stencils (one debuffed) + Joker | 22 | 0 | 22 | Stencil `x_mult` 4 (42404f6 3) |
| two Stencils, control | 22 | 22 | 22 | 4 |
| Stencil + debuffed Joker | 22 | 22 | 22 | 4 |
| Swashbuckler + debuffed polychrome Joker + Egg | 22 | 0 | 22 | `mult` 5 (42404f6 0) |
| Swashbuckler, control | 22 | 22 | 22 | 5 |
| Stencil + Swashbuckler + debuffed Stencil + debuffed Abstract | 22 | 0 | 22 | Stencil 3, Swashbuckler 10 |

Rust keeps the debuff through `preview_play` (else the debuffed joker would score and differ from the Lua patch).

**Classification: rule-fix candidate (Rust matches vanilla).** Lua 1.0.1o `card.lua:4203-4207` adds 1 per `'Joker
Stencil'` in `G.jokers.cards` with no debuff test; `card.lua:4240-4247` sums every other joker's `sell_cost`, no debuff
test (Steamodded dump `card.lua:4563-4567, 4600-4607` the same). 42404f6 adds `not debuff` at `jokers.py:1123` and
`:1995`. Rust `cards.rs:333`, `:334-342` follow Lua.

**Reachability.** At White Stake only Crimson Heart debuffs a joker (Rust `blind.rs:247, 411-433`; 42404f6
`game.py:3349`), a showdown boss: the last blind of a run, no shop follows. Reached: the live-blind callers (lookahead,
discard menu, honest and legacy views) at Ante 8. Not reached: shop C, `hand_pool`, `deck_value`. Stage 2 fixture: this
script on a real Crimson Heart state.

## 8 more Tarot kinds on `deck_value` (`dv_py.py` / `dv_rs.py`)

Copied from `deckvalue/dv_py.py` at 934463e (hash checked); only `TAROTS = ["c_magician","c_lovers","c_justice",
"c_heirophant","c_devil","c_moon","c_sun","c_world"]` changed. Mode `main 16`; all Python asserts passed.

| Seed | Valued targets | Boards | Combos | Equal | Pad-infeasible |
|---|---|---|---|---|---|
| 700103 | 280 | 8,960 | 38,605 | 38,605 | 0 |
| 700104 | 245 | 7,840 | 34,972 | 34,972 | 0 |
| 700105 | 301 | 9,632 | 42,000 | 42,000 | 0 |
| **Total** | 826 | **26,432** | **115,577** | **115,577** | 0 |

Seed 700103 reproduces Opus's 38,605 on 8,960 boards. This tests the scoring of a given after-Tarot pool (from Python's
`apply_tarot`); Opus's Stage 3 `UseConsumable` obligation stands.

**Stage 3 note: Fortune Teller on C3.** `deck_value.py:143` scores after-Tarot hands on the pre-Tarot view, so Fortune
Teller reads the pre-Tarot count with the Tarot still held. A Rust `UseConsumable` clone raises
`consumeable_usage.totals["tarot"]` by 1 (`batch_e.rs:82-89`). Stage 3 restores that count and the consumables area, or
builds the after-Tarot board with `from_dict` as `dv_rs.py` does; a Fortune Teller board belongs in Stage 3's C3 inputs.

## Other observations

- **Valuation's cache key ignores play counts.** `scripted_shop.py:202` keys the board cache on `levels.get(ht)` =
  `(chips, mult)`, so boards differing only in `played` / `played_this_round` share an entry. Hit when re-emitting the
  same joker objects on edited levels (`sb_py.py` now builds fresh objects). Production boards differ by Planet level,
  so no claimed effect on decisions; Stage 3's A gate would catch one. The port keeps this behaviour (one-to-one).

## Limits

Three shop states per family (six walks for swap), Antes 1-2 only; BS column not tested here (note above); no Tooth
state in the walks; debuff fixture sets the flag by hand; DV entries for Classes B-D are arguments, not runs.
