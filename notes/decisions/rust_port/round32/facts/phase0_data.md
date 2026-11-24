# Round 32 Phase 0 facts: archive joins (child D)

Written 24 Nov 2026 by an Opus 5.5 facts child against `round32/phase0_brief_data.md` (branch `round32`, head
6424a2515). Read-only work: no game, no Mac access, no commit, no edit outside the five outputs. Diagnostics ran on
Linux with `nice -n 10 taskset -c 0-1`.

- Script: `facts/phase0_joins.py` (about 1 minute on 2 cores). Output: `facts/phase0_joins.out`.
- Every number below names its output key in brackets, for example `[D1.sample_games]`.
- Rerun: `~/.cache/jdvenvs/py-rust023/bin/python notes/decisions/rust_port/round32/facts/phase0_joins.py > .../phase0_joins.out`.
  Flags: `--archive-root` (default `~/personal_projects/balatro_rl/archive`), `--r31-root` (default
  `~/balatro_backup/from_mac/round31/out`), `--lists-dir` (default `round32/lists`).
- Two runs gave byte-identical files. `phase0_joins.out` sha256 5f6882a8...; `lists/sample.tsv` sha256
  **42037e3a5220b0973cdb30e94391b2c9752680675408c9c681910a7debd5f41a**; `lists/identity30.tsv` sha256
  **ae6d73719d6ddb4115360a5728a910859e70775b9bdd77809633670139f0d156**.

## Summary

The frozen sample rebuilds exactly as item 2 states: 1,655 games on 599 deals (544 / 542 / 569 by copy), with all
341 Ante 8 Boss arrivals (186 inside the 500 hash-chosen deals). It is written in item 10's run order with a per-game
archive binding. The per-cell ceilings reproduce Opus r3's nine values to two decimals. The design-weighted sample gives
a sum of 12.41 points against the world's 12.49. Playing the 341 arrivals first costs 1.04 Mac hours (4.24 Linux), and
the whole sample costs 4.30 Mac hours (17.59 Linux) at the archived rate. The archive records every shop and pack
action the network and RR78 took, the cash before each one, and RR78's state hashes. It holds no shelf, pack content,
deck, hand level or menu at any shop decision. Round 31's records add per-step hashes and hand-phase snapshots but
also no shelves. The one partial exception is RR78's evaluation rows: at each exit in Antes 4-8 they give the count of
joker offers and the best-scored pair. Three shop actions never occur in any of the 1,655 games: RedeemVoucher,
SellConsumable and BuyAndUse. The network also never buys a playing card or a Spectral card from the shop and almost always skips
Arcana packs. A trigger that may act at any shop from Ante A on has an upper bound over every later loss of
12.4 points at A = 1, falling to 10.2 at A = 7 and 8.1 at A = 8. Within its horizon (through the next ante's Boss) the bound stays below the 0.363 floor for A = 1-3
(0.10 / 0.15 / 0.23) and reaches it from A = 4 (0.67). Because no offer is recorded, every offer-driven family has
the same bound. Only state-defined families such as "cash below the interest cap" can be bounded more tightly from
the archive.

## Loading and integrity

- `round30_check.world()` on `archive/round29/out` reads the 40 outs, each results file equal to the readout, and
  returns 3,000 games: 1,282 played treatment and 1,718 control fills `[load.world_*]`.
- The world reads `results.json.gz`, which gives neither a per-game file nor per-game `seconds`. The script therefore
  also indexes the 480 checkpoint files `B??_*/ckpt/*.jsonl.gz`, taking the treatment file for played games and the
  control file for fills `[load.ckpt_files_bound]`. Each file's sha256 equals the pin in `archive/round29/sha256.txt`
  `[load.ckpt_files_sha256_match_archive_pins]`. Each game's `row`, `events`, `blinds`, `hands`, `rr_log`, `ao_log` and
  `hand_events` in the checkpoint equal the world game's (0 mismatches, `[load.ckpt_vs_world_stream_mismatches]`).
- **Binding choice.** Round 31's lists (`scripts/round31_lists.py`, `round31/lists/manifest.json`) load the world
  through `world()` and bind each list file by its own sha256 and the plan's sha256. They name no archive file per
  game. So there is no precedent, and `sample.tsv` binds the **checkpoint part file** that holds each game, with that
  file's sha256.
- Stream counts agree with the row's own counters in every game (0 mismatching games for RR78 rerolls, swaps,
  evaluations, spend and steps, AO swaps and firings, engine steps, and per-visit network rerolls, reroll spend and
  pack opens) `[load.integrity_mismatch_games.*]`. No game skips a blind, and every game has one `NextRound` per shop
  visit and one shop after every blind but its last.
- **Keying.** Round 29 events carry no `step`. The script splits each game's event stream at its `NextRound` events,
  and visit i leads into blind i + 1. It checks that the visit's recorded ante is that blind's ante. "Ante" below
  always means **the ante of the next actual blind** (item 3). So the shop after the Ante 4 Boss counts as Ante 5.

## D1. The sample list

| Quantity | Value | Key |
|---|---:|---|
| Games / deals | 1,655 / 599 | `D1.sample_games`, `D1.sample_deals` |
| By copy (s1 / s2 / s3) | 544 / 542 / 569 | `D1.sample_games_copy*` |
| Ante 8 Boss arrivals (won / lost) | 341 (105 / 236) | `D1.a8_boss_arrivals*` |
| Arrivals inside the 500 deals / extra deals | 186 / 99 deals (155 games) | `D1.a8_boss_arrivals_inside_500`, `_extra_deals` |
| Games on the 500 deals / non-arrival games | 1,500 / 1,314 | `D1.games_on_500_deals`, `D1.non_arrival_games` |
| Design-weight sum (1 x 341 + 2 x 1,314) | 2,969 | `D1.design_weight_sum` |
| Played treatment / control fill | 745 / 910 | `D1.sample_played_treatment`, `_control_fill` |
| Checkpoint files referenced | 474 | `D1.sample_archive_files` |
| First / 500th deal in hash order | 980052 / 980064 | `D1.first_deal_in_hash_order` |

`lists/sample.tsv` has one row per game with these columns: `run_order` (1-1,655), `copy`, `deal`, `hash_rank` (1-1,000 by
SHA-256 of `round32-shop-records-v1:<deal>`), `in_500`, `a8_boss_arrival`, `source` (`played_treatment` or
`control_fill`), `archive_file` (relative to `archive/round29/out/`), `end_cell` (for example `A8_Boss`), `won`,
`design_weight` and `archive_sha256`. Run order follows item 10. Rows 1-341 are the arrivals, in the hash order of
their deal with copies s1-s3 inside a deal. Rows 342-1,655 are the other games of the 500 deals in hash order. The
first arrival is deal 980607 (rank 5) and row 342 is deal 980052 (rank 1).

## D2. World cells

Conversion = half the fraction of the cell's clears that went on to win, and 1 at the Ante 8 Boss. Ceiling = 100 x
losses / 3,000 x conversion. The world has 105 wins `[D2.world_wins]`. Rows come from `[D2.world.<cell>]` and
`[D2.sample_weighted.<cell>]`.

| Cell | Losses | Arrivals | Clears | Win given clear | Conversion | Ceiling (world) | Weighted losses | Ceiling (weighted, world conversion) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A8 Boss | 236 | 341 | 105 | 1.000 | 1 | **7.867** | 236 | 7.867 |
| A7 Boss | 323 | 706 | 383 | 0.274 | 0.137 | **1.476** | 310 | 1.416 |
| A6 Boss | 606 | 1,588 | 982 | 0.107 | 0.054 | **1.080** | 600 | 1.069 |
| A7 Big | 241 | 947 | 706 | 0.149 | 0.074 | **0.597** | 240 | 0.595 |
| A5 Boss | 475 | 2,357 | 1,882 | 0.056 | 0.028 | **0.442** | 478 | 0.445 |
| A6 Big | 273 | 1,861 | 1,588 | 0.066 | 0.033 | **0.301** | 270 | 0.298 |
| A8 Big | 37 | 378 | 341 | 0.308 | 0.154 | **0.190** | 36 | 0.185 |
| A4 Boss | 167 | 2,653 | 2,486 | 0.042 | 0.021 | 0.118 | 168 | 0.118 |
| A5 Big | 107 | 2,464 | 2,357 | 0.045 | 0.022 | 0.079 | 100 | 0.074 |
| A3 Boss | 106 | 2,802 | 2,696 | 0.039 | 0.019 | 0.069 | 116 | 0.075 |
| A7 Small | 35 | 982 | 947 | 0.111 | 0.055 | 0.065 | 32 | 0.059 |
| A2 Boss | 76 | 2,899 | 2,823 | 0.037 | 0.019 | 0.047 | 86 | 0.053 |
| A4 Big | 37 | 2,690 | 2,653 | 0.040 | 0.020 | 0.024 | 34 | 0.022 |
| A8 Small | 5 | 383 | 378 | 0.278 | 0.139 | 0.023 | 8 | 0.037 |
| A1 Boss | 36 | 2,958 | 2,922 | 0.036 | 0.018 | 0.022 | 38 | 0.023 |
| A6 Small | 21 | 1,882 | 1,861 | 0.056 | 0.028 | 0.020 | 18 | 0.017 |
| A5 Small | 22 | 2,486 | 2,464 | 0.043 | 0.021 | 0.016 | 20 | 0.014 |
| A1 Small | 23 | 3,000 | 2,977 | 0.035 | 0.018 | 0.014 | 18 | 0.011 |
| A1 Big | 19 | 2,977 | 2,958 | 0.036 | 0.018 | 0.011 | 14 | 0.008 |
| A3 Big | 17 | 2,819 | 2,802 | 0.037 | 0.019 | 0.011 | 18 | 0.011 |
| A2 Big | 14 | 2,913 | 2,899 | 0.036 | 0.018 | 0.009 | 12 | 0.007 |
| A2 Small | 9 | 2,922 | 2,913 | 0.036 | 0.018 | 0.005 | 8 | 0.005 |
| A4 Small | 6 | 2,696 | 2,690 | 0.039 | 0.020 | 0.004 | 2 | 0.001 |
| A3 Small | 4 | 2,823 | 2,819 | 0.037 | 0.019 | 0.003 | 2 | 0.001 |
| **Sum** | | | | | | **12.490** | | **12.412** |

- **Reproduced.** Opus r3's nine ceilings (A8 Boss 7.87, A7 Boss 1.48, A6 Boss 1.08, A7 Big 0.60, A5 Boss 0.44, A6
  Big 0.30, A8 Big 0.19, A4 Boss 0.12, A5 Big 0.08) all match at two decimals. The definitions are the same: "clears"
  are Opus's "reach" (cells the game beat), and wins-after counts the won games among them.
- **Weighted.** Item 9 weights N and keeps the archived conversion, so the weighted column uses the world conversion.
  The A8 Boss census is exact (weight 1). The other cells move by sampling noise, the largest being A7 Boss (310
  against 323). As a sensitivity, using the sample's own weighted conversion gives a sum of 12.448
  `[D2.sample_weighted.sum_ceilings_sample_conv]` (each cell's `conversion_sample` is in the output).
- Floor 0.363029 points `[D2.floor_points]`. Only five cells reach it on their own: A8 Boss, A7 Boss, A6 Boss, A7 Big
  and A5 Boss.

## D3. Shop decisions in the archive

**Sources.** Each count comes from one archive stream:
- `events`: every shop- and pack-phase step, network and scripted. `rule` is `""` for the network, `RR` for RR78
  rerolls and `RAO` for R's trade steps. Each row has `action`, `key`, `set`, `cost` and `dollars` (cash before the
  step).
- `hand_events`: sells and uses during a blind.
- `rr_log`: R's checks and RR78's rerolls, with price, interest cap and hashes.
- `ao_log`: AO firings and swaps. AO's swaps are not in `events`.
- `row`: per-visit entry cash `dollars_at_shops` and `interest`.

Sample totals over all 1,655 games, by the ante of the next blind (`[D3.ante<a>.<metric>]`; each line also splits by copy):

| Ante | Visits | Net Joker buys | Net Planet buys | Net Tarot buys | Buffoon packs | Celestial | Arcana | Standard | Spectral | Planets used (shop) | Tarots used (shop) | Net sells | Net rerolls ($) | RR78 rerolls ($) | R checks | R trades | AO swaps | Interest paid ($) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 3,285 | 2,323 | 117 | 3 | 1,702 | 43 | 4 | 9 | 1 | 117 | 3 | 19 | 236 (1,006) | 0 | 0 | 0 | 0 | 429 |
| 2 | 4,846 | 3,311 | 229 | 8 | 601 | 80 | 9 | 11 | 2 | 236 | 14 | 460 | 1,019 (4,571) | 0 | 0 | 0 | 0 | 4,105 |
| 3 | 4,690 | 2,098 | 298 | 31 | 207 | 22 | 1 | 6 | 2 | 316 | 22 | 1,373 | 1,329 (6,341) | 0 | 0 | 0 | 871 | 13,472 |
| 4 | 4,478 | 1,413 | 300 | 47 | 81 | 22 | 2 | 5 | 1 | 321 | 33 | 1,187 | 1,559 (7,620) | 5,139 (30,414) | 9,617 | 677 | 578 | 19,829 |
| 5 | 4,121 | 968 | 315 | 63 | 71 | 18 | 2 | 14 | 0 | 358 | 57 | 794 | 1,596 (7,848) | 4,230 (23,816) | 8,351 | 502 | 637 | 19,661 |
| 6 | 3,141 | 538 | 254 | 50 | 43 | 17 | 6 | 16 | 0 | 277 | 42 | 438 | 1,341 (6,680) | 3,075 (17,355) | 6,216 | 231 | 343 | 15,225 |
| 7 | 1,810 | 201 | 159 | 29 | 20 | 8 | 4 | 4 | 2 | 175 | 24 | 157 | 789 (3,946) | 1,638 (9,294) | 3,448 | 115 | 183 | 8,755 |
| 8 | 1,063 | 89 | 89 | 15 | 8 | 3 | 1 | 5 | 0 | 94 | 9 | 75 | 453 (2,268) | 891 (5,098) | 1,954 | 54 | 74 | 5,095 |

Totals `[D3.total.*]`:
- 27,434 visits.
- Network buys: Jokers 10,941 ($55,366), Planets 1,761 ($5,262), Tarots 246 ($738). There are **0** shop buys of a
  Spectral card or a playing card and **0** voucher redemptions.
- Packs opened: Buffoon 2,733, Celestial 213, Standard 70, Arcana 29, Spectral 8.
- Picks: Buffoon 2,665 Jokers, Celestial 216 Planets, Standard 69 cards (42 enhanced), Spectral 6, Arcana 1 Tarot.
- Skips: Buffoon 190, **Arcana 28 of 29**, Spectral 2, Standard 4, Celestial 3.
- Uses in the shop: Planets 1,894, Tarots 204. During blinds: 3 uses and 117 sells `[D3.total.hand_phase.*]`.
- Uses by key `[D3.total.use_key.*]`. Planets: Uranus (Two Pair) 739, Mercury (Pair) 510, Saturn (Straight) 229,
  Pluto (High Card) 114, Neptune (Straight Flush) 93, Mars (Four of a Kind) 69, Venus (Three of a Kind) 60, Earth
  (Full House) 56, Jupiter (Flush) 24. Tarots: High Priestess 61, Wheel of Fortune 58, Temperance 27, Hermit 25,
  Fool 19, Judgement 13, Emperor 1. **No Tarot that targets playing cards was ever used.** Every Tarot used acts
  without a card target.
- **Targets are not recorded.** `event()` logs only the consumable (the entity). A Planet's key fixes its hand type,
  and the Tarots used take no card target, so for the sample nothing is lost. A future targeting use would have no
  record.
- Network sells: 4,503 in the shop and 55 during pack opening. R trades: 1,579 (each one sell plus one buy, $8,589).
- Rerolls: network 8,322 ($40,280), RR78 14,973 ($85,977).
- R checks (evaluations): 29,586. AO: 19,303 firings, 1,291 of them changing, 2,686 swaps. Interest paid: $86,571.

**Copies differ** `[D3.ante5-8.*]`. From Ante 4 on, s3 opens **no** Celestial pack. s2 buys far fewer Planets than
s1 and s3 (at Ante 5: 45 against 160 and 110). s1 rerolls through the network least and RR78 rerolls for it most.
Item 9's "appears in all three copies" therefore bites for pack classes.

**Cash at the shop, by ante** (sample visits, `[D3.ante<a>.cash.*]`; p10 / p50 / p90):

| Ante | Entry | Exit after RR78 (the `NextRound` row's `dollars`) | Exit before RR78 (RR78's first check, Antes 4-8 only) |
|---|---|---|---|
| 1 | 7 / 9 / 12 | 0 / 3 / 7 | |
| 2 | 8 / 13 / 20 | 2 / 8 / 16 | |
| 3 | 13 / 26 / 43 | 8 / 22 / 40 | |
| 4 | 23 / 39 / 57 | 18 / 28 / 45 | 18 / 37 / 55 |
| 5 | 34 / 39 / 66 | 25 / 28 / 61 | 27 / 37 / 62 |
| 6 | 35 / 39 / 96 | 25 / 28 / 92 | 28 / 37 / 93 |
| 7 | 35 / 39 / 134 | 25 / 29 / 130 | 29 / 38 / 130 |
| 8 | 35 / 40 / 166 | 25 / 29 / 161 | 29 / 39 / 161 |

The interest cap is 25 at every RR78 reroll row in the sample, since no voucher is ever redeemed
`[D3.total.rr_interest_cap_not_25]`. RR78 spends cash down to its floor of 25 and stops there. Of 14,613 sample
firings `[D3.total.rr_firing_stop.*]`, 9,817 stop at the floor, 2,708 at `cash_joker`, 1,579 on a swap, 300 on
`outcome`, 114 at the cap of 5 and 95 on `illegal`.

**Wins against losses** at Antes 5-8, per visit, on the 1,500 games of the 500 deals (`[D3.per_visit_1500.*]`).
Games that went on to win entered Ante 5-8 shops with more cash (62 / 79 / 94 / 107 against 41 / 44 / 51 / 59). They
rerolled about half as often (network 0.21-0.31 against 0.41-0.49 per visit; RR78 0.64-0.75 against 0.97-1.06). They
bought slightly fewer Planets per visit (0.05-0.08 against 0.08-0.10). These are outcome-conditioned descriptions, not effects.

## D4. What the archive cannot answer

Round 29 streams per game `[D4.r29.streams]`: `af_changes af_sales ao_log blinds events game_end hand_events hands
lh_log offers rr_log rr_track`. The `offers` stream is empty in all 3,000 games `[D4.r29.offers_stream_nonempty_games]`.
An event row has only `action ante cost dollars key phase rule seed set` `[D4.r29.event_columns]`, with no step.

Round 31 pilot records (`from_mac/round31/out`):
- smoke 36, pilot 1,305 and shadow 467 checkpoint games. Each carries `events` with `step` and a per-step `trace` of
  (step, action index, engine state hash).
- `offers` is empty in every game and every results file `[D4.r31.*.offers_nonempty]`.
- The 423 shadow captures are full engine snapshots, all in `selecting_hand` at an LD decision. None has a non-empty
  `shop_jokers`, `shop_booster`, `shop_vouchers` or `pack_cards` area `[D4.r31.capture_phases]`,
  `[D4.r31.capture_nonempty_shop_areas]`.

Item 4 fields, one line each (A = absent, P = partial, R = recorded):
- **Shelf at entry**: A.
- **Shelf after each network reroll**: A.
- **Shelf after each RR78 reroll**: P. Each R check after a reroll records `n_offers` (joker offers on the shelf) and
  the best-scored pair's `buy_key`, `buy_slot`, `buy_sid` and `cost`. The reroll row itself carries `hash_after`. This holds at Antes
  4-8 only. 28,132 of 50,048 world checks name a pair `[D4.r29.rr_eval_rows_with_buy_key]`. Booster and voucher slots
  and non-joker cards are not recorded.
- **Shelf at the network's proposed exit**: P. RR78's first check (k = 0) gives the joker-offer count and best pair,
  Antes 4-8.
- **Shelf after the last scripted step**: A (only RR78's last check's joker count).
- **Pack contents**: A. Only the picked card's key and set (`PickPackCard`) are recorded.
- **Offer identity and exit reason**: P. Bought items have key, set and cost. RR78 `firing_stop` and AO's no-op
  `reason` are recorded. There is no identity for unbought offers and no network exit reason.
- **Cash**: R. It is recorded before every recorded shop or pack step (`dollars`) and at visit entry.
- **Sale values**: P. The best pair's `sell_value` per R check, and `sell_cost` on the blind entry and end boards.
  Nothing per shop decision.
- **Interest cap**: P (RR78 reroll rows only, always 25). **Interest paid**: R (per visit).
- **Reroll price**: R (`cost` on every Reroll row; `price` on RR78 rows).
- **Ordered board with editions and counters**: P. There is a full JSON board at each blind's entry and end, and AO's
  `board_before` and `board_after` keys at each exit in Antes 3-8. There is no board at shop decisions.
- **Deck summary**: A.
- **Hand levels**: A. They can be derived from planet uses; see the check under D6, which matches 387 of 423
  captures.
- **Consumables held**: A. Uses are recorded; holdings are not.
- **Vouchers**: A for offers. Ownership is known to be none (no RedeemVoucher anywhere).
- **The action and its decision point**: P. Action, key, set, cost, rule and phase are recorded. Round 29 has no step,
  action index or mask; Round 31 adds step and action index.
- **Each scripted rule's stop reason**: P (RR78 `firing_stop`, AO `reason`). There is no per-step stop reason.
- **Every R pair**: P. Only the best pair per check, plus counts (`pairs_legal`, `inel_*`).
- **Menu information (mask, action table)**: A.
- **Decision-state artifact (public pool, legality, targeting, continuation inputs)**: A. The Round 31 captures are
  hand-phase snapshots for LD, not shop states.
- **Illegal / masked / rule-excluded distinction**: A. RR78's `inel_*` counts cover its own pairs only.
- **State hash at shop decisions**: P. RR78's `hash_before` and `hash_after` are recorded at Round 29 firings, and
  Round 31's `trace` records one at every step.

## D5. The mask check from data

Shop- and pack-phase steps taken in the 1,655 sample games (`[D5.taken.*]`):

| Phase | Action | Taken by | Count |
|---|---|---|---:|
| shop | NextRound | network | 27,434 |
| shop | Reroll | RR78 | 14,973 |
| shop | BuyCard | network | 12,948 |
| shop | Reroll | network | 8,322 |
| shop | SellJoker | network | 4,503 |
| shop | OpenBooster | network | 3,053 |
| shop | SwapJokersLeft or SwapJokersRight | AO (`ao_log`; direction not recorded) | 2,686 |
| shop | UseConsumable | network | 2,098 |
| shop | BuyCard | R (`RAO`) | 1,579 |
| shop | SellJoker | R (`RAO`) | 1,579 |
| pack_opening | PickPackCard | network | 2,957 |
| pack_opening | SkipPack | network | 227 |
| pack_opening | SellJoker | network | 55 |
| selecting_hand | SellJoker | network (`hand_events`) | 117 |
| selecting_hand | UseConsumable | network (`hand_events`) | 3 |

All 23 `jackdaw.env.ActionType` names, with their shop- and pack-phase counts, are under `[D5.action_type.*]`. Shop
actions that **never occur**:
- **RedeemVoucher** (12): 0.
- **SellConsumable** (10): 0.
- **BuyAndUse** (22): 0.
- **SwapJokersLeft and SwapJokersRight** (15, 16): never taken by the network. AO takes them 2,686 times, recorded only
  in `ao_log`.
- Within the actions that do occur: no BuyCard of a Spectral or playing card, 28 of 29 Arcana packs skipped with 1
  pick, and no use of a Tarot that targets playing cards (D3). Inferred: card-targeting consumable actions may be
  missing from the network's menu, which would also explain the Arcana skips.

The data cannot tell whether these were masked, offered and declined, or never offered. That is the code-side check's
job.

## D6. Inputs for freezing triggers

**Method.**
- For each earliest ante A, count the losing sample games that visit a shop leading into a blind of ante >= A before
  they lose. Each game counts once, at its loss cell, with its design weight.
- E_max = sum over loss cells of 100 x N / 3,000 x the world conversion.
- "All later" sums every later loss cell.
- "Horizon" keeps only the loss cells through the Boss of (the first qualifying shop's ante + 1).
- The first actionable decision lies on the baseline's own path, so an archive condition on baseline state is exact
  at that point.
- The horizon value assumes the trigger first acts at the first qualifying shop. A trigger with a stricter state
  condition can act first later and so carries a later horizon, as the economy rows show.

**Offer-driven families share one bound.** Planets and Celestial packs, Tarots and Arcana packs, Standard packs,
Spectral packs, vouchers, the reroll economy and joker trades all have the same bound. No archive field restricts
where their offers appear:
- Two booster slots and a voucher slot are stocked at every shop. This is a game rule, not checked in the engine here.
- No voucher was ever redeemed, so (inferred) a voucher is on the shelf at every visit.
- A reroll is available at every shop when cash covers its price.

Design-weighted, `[D6.sample_weighted.generic_any_shop.A<A>]` (the world column is `[D6.world.generic_any_shop.A<A>]`):

| Earliest ante A | Losing games (weighted) | E_max, all later | E_max, horizon | Horizon >= 0.363? | World horizon (calibration) |
|---:|---:|---:|---:|:---:|---:|
| 1 | 2,846 | 12.40 | 0.096 | no | 0.094 |
| 2 | 2,794 | 12.37 | 0.153 | no | 0.143 |
| 3 | 2,688 | 12.31 | 0.230 | no | 0.228 |
| 4 | 2,552 | 12.22 | 0.675 | yes | 0.683 |
| 5 | 2,348 | 12.08 | 1.917 | yes | 1.937 |
| 6 | 1,750 | 11.54 | 3.454 | yes | 3.538 |
| 7 | 862 | 10.16 | 10.159 | yes | 10.218 |
| 8 | 280 | 8.09 | 8.089 | yes | 8.080 |

- The world column reproduces Opus r2/r3's horizon-2 sums (0.14, 0.23, 0.68, 1.94, 3.54, 10.22 for A = 2-7).
- The weighted counts by loss cell for each A are under `[D6.sample_weighted.generic_any_shop.A<A>.by_cell]`.
- **Reading.** All-later E_max clears the floor from any A. So no family can fail item 9 on all-later exposure until
  the capture shows its offers. Within the horizon, a trigger that first acts in Ante 1-3 cannot reach 0.363 even
  with perfect saves. To have room within its horizon, it must first act at an Ante 4+ shop, or carry a state
  condition that moves its first action there.

**Economy obstacles (state-defined, bounded from the archive).**
- "Cash below the interest cap (25) at any recorded step in the visit" uses the minimum `dollars` over the visit's
  recorded steps. This is exact for steps taken. AO swaps do not change cash.
- Counting only network decisions, with the exit at its cash before RR78 fired, gives the same visits: 12,082 sample
  visits either way, and 0 visits fall below 25 only at an RR78 step or the post-RR78 exit row
  `[D6.economy.*]`, `[D6.sample_weighted.economy_cash_below_cap_network_decision.*]`.
- "Below the cap at entry" uses entry cash.
- Both are on the sample, design-weighted (`[D6.sample_weighted.economy_*]`):

| A | Any recorded step: losing games / all later / horizon | At entry: losing games / all later / horizon |
|---:|---|---|
| 3 | 2,239 / 9.43 / 0.53 | 1,969 / 8.22 / 0.39 |
| 4 | 826 / 3.06 / 1.10 | 555 / 2.20 / 0.77 |
| 5 | 472 / 2.22 / 1.27 | 261 / 1.22 / 0.97 |
| 6 | 266 / 1.55 / 1.24 | 144 / 1.04 / 0.94 |
| 7 | 106 / 1.14 / 1.14 | 71 / 0.86 / 0.86 |
| 8 | 29 / 0.74 / 0.74 | 24 / 0.63 / 0.63 |

For A = 1 and 2, the economy rows equal or nearly equal the generic rows, because nearly every early shop has cash
below 25. Every economy
row from A = 3 on keeps room above the floor.

**Joker trades (context, not a bound).** RR78's first check saw at least one joker offer at 12,719 of 14,613 sample
exits in Antes 4-8 `[D3.ante<a>.rr_firing.n_offers>=1]`. A trigger restricted to those exits has a bound only slightly
below the generic Ante 4+ rows `[D6.sample_weighted.rr_exit_joker_offer_seen.*]`. A joker trade acting before the exit
has no archive-visible offer. Its bound is the generic row.

**Descriptive context (outcome-conditioned, not usable in a trigger).** These are losing sample games at the named
cells, unweighted (`[D6.context.<cell>.*]`). Cash is p10 / p50 / p90 at the last shop before the loss. "Levelled" means
the hand type played most in the losing blind had received a Planet (shop use or pack pick) or Black Hole before that
blind.

| Cell | Games | Entry cash | Exit cash after RR78 | Entry below 25 | Top hand levelled |
|---|---:|---|---|---:|---:|
| A5 Big | 50 | 17 / 36 / 40 | 14 / 28 / 30 | 8 | 17 (34%) |
| A5 Boss | 239 | 29 / 37 / 42 | 20 / 27 / 30 | 20 | 53 (22%) |
| A6 Big | 135 | 29 / 36 / 41 | 21 / 27 / 30 | 6 | 45 (33%) |
| A6 Boss | 300 | 34 / 37 / 52 | 25 / 28 / 32 | 13 | 78 (26%) |
| A7 Big | 120 | 29 / 36 / 42 | 22 / 27 / 36 | 10 | 31 (26%) |
| A7 Boss | 155 | 34 / 38 / 104 | 25 / 28 / 92 | 5 | 41 (26%) |
| A8 Boss | 236 | 34 / 38 / 152 | 25 / 29 / 148 | 13 | 76 (32%) |

**Hand-level check (settles whether a pack pick levels a hand).** This uses the 423 Round 31 shadow captures and their
games' step-stamped events `[D6.levels_check.*]`:
- Event-derived planet uses equal the engine's own `consumeable_usage` in **423 of 423** captures when
  `PickPackCard` Planets count as uses. Without them, 377 of 423 match. A pack pick is a use.
- Event-derived hand levels equal the captured levels in 387 of 423 captures (354 without picks). Of the 36 that
  differ, 27 met The Arm (which lowers a level) and 2 hold Space Joker or Burnt Joker. 7 are unexplained (inferred:
  such a joker held earlier and since sold).
- The "levelled" column above is therefore inferred. It is close but not exact.

## D6b. The identity-pair list

`lists/identity30.tsv` walks the sample's deals in hash order (copies s1-s3 within a deal). For each required feature
in item 5b's order it takes the first game covering it, then fills to 30 in walk order. The first 30 games of the walk
(the 10 lowest-ranked deals: 980052, 980254, 980112, 980071, 980607, 980595, 980442, 980301, 980924 and 980000)
already cover every feature, so the list is exactly those 30 games `[D6b.max_walk_index]`.

| Feature (definition) | First game (copy, deal, walk index) | Games in the 30 |
|---|---|---:|
| Network buy (BuyCard, rule "") | s1 980052, 1 | 29 |
| Network reroll (Reroll, rule "") | s1 980052, 1 | 28 |
| RR78 reroll without a trade (a firing with >= 1 reroll and no swap) | s1 980254, 4 | 17 |
| RR78 reroll followed by a trade (`firing_swap_k` >= 1) | s1 980254, 4 | 12 |
| Pack open and pick | s1 980052, 1 | 30 |
| A real AO swap (`ao_log.changed` = 1) | s1 980254, 4 | 8 |
| An Ante 8 loss | s1 980607, 13 (an A8 Boss loss) | 1 |
| A win | s3 980442, 21 | 1 |
| Played treatment source game | s1 980112, 7 | 11 |
| Control-fill source game | s1 980052, 1 | 19 |

All 10 required features are detectable from the archive streams `[D6b.required_features_covered]`. The columns are
`walk_index`, `copy`, `deal`, `hash_rank`, `chosen_for` (the features it was picked for, or `fill`), `features` (all
it covers), `source`, `end_cell`, `won`, `run_order` (its row in `sample.tsv`), `archive_file` and `archive_sha256`.
- Only one Ante 8 loss and one win fall in the 30.
- Feature counts across the whole sample are under `[D6b.sample_games_with_feature]`. For example, 680 games have a
  real AO swap and 688 have an RR78 reroll followed by a trade.

## D6c. Decision counts

Per sampled game, mean / p95 / max, and the total over 1,655 games (`[D6c.*]`):

| Count | Mean | p95 | Max | Total |
|---|---:|---:|---:|---:|
| Shop visits | 16.58 | 23 | 23 | 27,434 |
| Network shop decisions (shop-phase steps, rule "", NextRound included) | 35.26 | 53 | 78 | 58,358 |
| Pack decisions (pack_opening steps) | 1.96 | 4 | 9 | 3,239 |
| RR78 helper steps (rerolls plus R trade steps) | 10.96 | 28 | 49 | 18,131 |
| of which RR78 rerolls | 9.05 | 24 | 45 | 14,973 |
| R trade checks (`rr_log` evaluations) | 17.88 | 39 | 60 | 29,586 |
| RR78 firings | 8.83 | 15 | 15 | 14,613 |
| AO steps (swaps) | 1.62 | 7 | 17 | 2,686 |
| AO firings | 11.66 | 18 | 18 | 19,303 |
| **All shop and pack steps (events plus AO swaps)** | **49.80** | **77** | **100** | **82,414** |

For the disk estimate: about 82,400 recorded steps and 29,600 R checks over the sample. Item 4 also asks for shelf
records after every RR78 reroll, which is about 15,000 more shelf snapshots.

## D7. Timing of the archived games

All `seconds` are checkpoint worker-seconds on the Mac at W = 12 (`[D7.*]`).
- All 3,000: mean 103.01 s, sum 309,035 s.
- The sample: mean 104.00 s, sum **172,118 s**.
- By copy (all / sample): s1 106.08 / 105.90, s2 102.74 / 102.78, s3 100.22 / 103.34.
- By end ante (sample): Antes 1-3 under 2.1 s, Ante 4 55.4, Ante 5 88.4, Ante 6 119.2, Ante 7 144.7, Ante 8 123.3.
  The won games average 98.2 s.

The forecast in item 10's run order uses the councils' inherited rates `[D7.rates]`:
- Mac: worker-seconds x 1.08 / 12 / 3,600. The 1.08 is Round 31's measured elapsed factor, 1.0773.
- Linux: worker-seconds x 2.70 x 1.09 / 8 / 3,600. The 2.70 is the clean Linux/Mac ratio in
  `round29/facts/data_facts.md:220`. The 1.09 is inherited from Sol r1/r2 with no source in the files read here.

| Point in run order | Worker-seconds | Mac hours | Linux hours |
|---|---:|---:|---:|
| After the 341 arrivals | 41,540 | **1.04** | 4.24 |
| + first 100 of the 500 deals | 68,536 | 1.71 | 7.00 |
| + 250 deals | 107,257 | 2.68 | 10.96 |
| + 400 deals | 144,822 | 3.62 | 14.80 |
| + all 500 deals (the full sample) | 172,118 | **4.30** | **17.59** |
| (All 3,000 games, for comparison) | 309,035 | 7.73 | 31.58 |

- These match the lever decision's 1.0 / 4.30 / 17.59.
- They are archive-rate projections. They exclude the identity batch, the recorder's overhead and the Round 32 head's
  speed. Round 31's games ran at 136.6 s against Round 29's 103 s (`advisor/round32_lever_sol_r1.md`; not in the
  `.out`).

## Files read

- `notes/decisions/rust_port/round32/phase0_brief_data.md`, `lever_decision.md`, `lever_brief.md`.
- `notes/decisions/rust_port/advisor/round32_lever_opus_r2.md`, `round32_lever_opus_r3.md`, `round32_lever_sol_r1.md`
  (Round 31's 136.6 s per game), `round32_lever_sol_r2.md`.
- `notes/decisions/rust_port/round31/closeout/closeout_facts.json` (elapsed factor 1.0773),
  `round31/build_report.md`, `round31/lists/manifest.json`, `scripts/round31_lists.py` (the binding precedent).
- `notes/decisions/rust_port/round31/facts/plan_facts_ops.md` (O1, O5).
- `notes/decisions/rust_port/round30/facts/trackS.md:165-186`.
- `notes/decisions/rust_port/round29/facts/data_facts.md:210-228`.
- `data/round29_lhf_980000/pairs.csv` and `README.md`.
- `scripts/round30_check.py` (`world`), `round29_record.py` (`load`), `round29_check.py` and `round28_check.py`
  (`games_of`), and `round27_check.py` (`read_out`).
- `scripts/rust_scripted_shop.py` (`event`, the RR, R and AO firing code, `TARGET_LIST`, `OFFER_AREAS`),
  `replacement_rule.py` (`SHOP_PHASES`, the swap counters) and `rust_shop_panel.py` (event columns, the Round 31
  trace).
- `jackdaw.env.ActionType`.
- `archive/round29/out/B??_{control,treatment}/` (results, checkpoint parts, manifests) and `archive/round29/sha256.txt`.
- `~/balatro_backup/from_mac/round31/out/{smoke,pilot,shadow}/` (checkpoints, `panel/results.json.gz`, shadow captures,
  `pilot/manifest.json`).
- Council recounts used only for comparison: `/tmp/round32_lever_opus/{load,r2_sample,r2_reach,r2_ceil,r3_order,a1-a8}.py`
  and `/tmp/round32_lever_sol/{round2_check,round3_prefix}.py`.
