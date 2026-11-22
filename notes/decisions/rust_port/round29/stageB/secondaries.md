# Round 29 Stage B: the three missing secondaries

Written 23 Nov 2026 from the raw Stage B outs by `secondaries.py` (numbers in `secondaries.json`). The plan declared
these measures in section 8, "Secondaries (declared now, descriptive)", and the readout left them out. They are
descriptive and change no verdict. `readoutB.json` (sha256 d99bef1c) is read, not rewritten.

The script reads all 40 outs listed in `progress.tsv` with the checker's own readers: `round27_check.read_out`,
`round29_check.games_of` and `round29_check.ckpt_timings`. It finds 3,000 control games and 1,282 played treatment
games, with no game seen twice. The zero-filled treatment world (the played treatment game where there is one, else
the control game) gives P = +0.15267, the same value the readout reports. This shows the world used here is the
verdict's world. In that world LHF wins 105 games and the control 104 (8 gained, 7 lost), a win difference of +0.0003
per game (95% interval -0.0022 to +0.0029; `readoutB.json` `measures.wins`). The Stage B win-rate effect is unresolved.

## 1. Seconds per game

Each game's `seconds` comes from its checkpoint line: the worker's time for that one game on the Mac at W = 12, not
the job's elapsed time (W = 12 is set in `stageB_mac.sh` line 33). Every game has exactly one checkpoint line, and that line matches the checked game. p90 is
`numpy.percentile(x, 90)` with linear interpolation.

Chunks B11 and B16 are left out of the headline. Their control jobs were stopped and resumed, so the games in flight
at the stop were played again. The headline drops both arms of those two chunks, 300 control and 127 treatment games. The
treatment jobs were not paused; they are dropped so that both arms cover the same deals.

| Headline (no B11, B16) | Games | Mean | Median | p90 |
|---|---|---|---|---|
| Control LH2RR78AOa4, all copies | 2,700 | 96.3 | 90.4 | 183.7 |
| copy 1 / 2 / 3 | 900 each | 98.8 / 95.9 / 94.4 | 91.1 / 91.5 / 88.9 | 187.9 / 176.5 / 183.8 |
| Treatment LHF2RR78AOa4, played games | 1,155 | 117.3 | 109.4 | 198.9 |
| copy 1 / 2 / 3 | 391 / 383 / 381 | 119.9 / 115.1 / 116.9 | 111.4 / 107.5 / 111.4 | 202.7 / 195.9 / 194.4 |

The two arms' rows are not like for like. The treatment plays only the eligible pairs and the skip-check sample, and
those games run longer. Comparing the same 1,155 pairs, the control averages 103.4 s, the treatment 117.3 s, and the
difference is +14.0 s per game (median +5.7 s; by copy +15.2 / +14.3 / +12.4). Time is never zero-filled.

With all chunks included, the figures are close: control 97.04 s mean over 3,000 games, treatment 118.64 s over 1,282,
and +13.98 s paired. These equal the Sol council note to the cent, which checks the reader. The 300 control games in
the paused chunks average 103.3 s (`paused_chunks_only` in the JSON), slightly above the rest.

## 2. Boss-list agreement (section 6)

`boss_list.boss_list` built the no-play list for deals 980000-980999. The engine method and the replica method agree
on every deal. This steps CashOut on edited snapshots and plays no hand. The tool reads `blinds.csv` files, and the
Stage B outs have none. An adapter in the script writes each game's raw blind rows (seed, ante, slot, blind_key) into
temporary `blinds.csv` files. The script then calls the tool's own `recorded_bosses` and `agreement`, unchanged.

| Recorded Boss pairs (unique deal, ante) | Pairs | Agree | Disagree | Two keys | Unlisted |
|---|---|---|---|---|---|
| **Control games (headline)** | **6,239** | **6,239** | 0 | 0 | 0 |
| Played treatment games | 3,668 | 3,668 | 0 | 0 | 0 |
| Both arms pooled | 6,314 | 6,314 | 0 | 0 | 0 |

The pre-game list matched every Boss the control games met. Counted per game rather than per pair, all 16,188 control
Boss rows match. Sol's 6,314 pairs is the both-arms count; the plan asks for the control games, which have 6,239.

## 3. The Obelisk line (standing rule)

The definition is the handoff's standing item ("games holding per copy, top-hand rate vs same antes without, lead
>= 6 / >= 10 by Antes 1-5 / 6+, board xMult"). The code is `shop16_check.obelisk_stats`, run once per copy.

The **top-hand rate** is that code's `reset` flag: the hand type played was already the game's most-played type, or
tied for it, before that hand. The "without" rate uses hands at the same antes played in blinds that started without
Obelisk on the board. **xMult** counts Obelisk readings on the entry and end boards of each blind, so its n counts readings, not
games.

| | Control | Treatment, zero-filled |
|---|---|---|
| Games holding Obelisk, copy 1 / 2 / 3 | 7 / 5 / 11 | 7 / 5 / 11 |
| Top-hand rate while holding | 108 / 472 = 0.23 | 113 / 471 = 0.24 |
| Top-hand rate without, same antes | 40,952 / 103,900 = 0.39 | 40,024 / 101,963 = 0.39 |
| Hands with lead >= 6, Antes 1-5 / 6+ | 6 / 0 | 7 / 0 |
| Hands with lead >= 10, Antes 1-5 / 6+ | 0 / 0 | 0 / 0 |
| Board xMult, mean (readings) | 1.65 (462) | 1.58 (456) |

The played-only treatment games hold Obelisk in 3 / 1 / 5 games by copy (41 / 193 top-hand while holding). Per-copy
hand counts by ante band are in the JSON. The two "without" pools cover different antes: Antes 1-8 for the control,
where some Obelisk hands came at Ante 8, and Antes 1-7 for the treatment, where none did. That is why the treatment's
pool is about 1,900 hands smaller. While holding Obelisk, the agent plays its most-played hand less often than without
(0.23 in the control and 0.24 in the treatment, against 0.39 in each arm). No hand reaches a lead of 10, and the 6 and 7 hands with a lead of 6 or more are all in copy 3 at
Antes 1-5.

**Match with Sol.** Every Obelisk figure in the Sol council note (`advisor/round29_verdict_sol_r1.md`) is reproduced
exactly: holding counts in both arms and played-only, the four top-hand fractions, the lead counts and both xMult
means with their n.

## Reproduce

```bash
nice -n 19 taskset -c 0-1 ~/.cache/jdvenvs/py-rust023/bin/python \
    notes/decisions/rust_port/round29/stageB/secondaries.py
```

It takes about 40 s on 2 cores. It asserts the readout's sha256, the game counts, P and the checkpoint timing checks
before it writes.
