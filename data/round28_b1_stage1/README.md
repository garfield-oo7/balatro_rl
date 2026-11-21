# data/round28_b1_stage1

Round 28 (B1) Stage 1, the exact-pair pilot on spent deals, recorded by `scripts/round28_record.py build` from the two
raw Linux outs: Stage 1a (`jobs/round28/out/stage1a`, LH2RR78AOa4 reruns, results.json sha256 082abb6d...) and Stage 1b
(`jobs/round28/out/stage1b`, LH2RR78B1AOa4, sha256 ae3c38ed...). Lab-notebook entry 67 (`round28-b1-last-shop`). The
raw outs are archived in `archive/round28/out/` (see `notes/decisions/rust_port/round28/retention.md`).

**One row per (copy, deal) pair, 388 rows.** These are the pairs of `notes/decisions/rust_port/round28/stage1/
stage1_list.txt`: the three shop13c finals (`copy` 1-3), greedy, obs v2, build 550cda510, on deals 964000-965249
(block A) and 966000-966599 (block B). Both blocks were played before by shop25 and Round 27, so the result is
descriptive. The control columns come from the Stage 1a rerun, as in the readout. The rerun equals the Mac record of
Round 27 on all 388 pairs (`identity_1a.json`).

| Column | Meaning |
|---|---|
| `kind` | `pool_A` (240) or `pool_B` (113): RR78's firing at the last shop before the Ante 8 Boss (blinds_done 23) stopped on its cash floor, so B1 acts. `skip_illegal` (5): that firing stopped because the engine offered no reroll. `skip_hashed` (30): 10 per copy of the other exit-23 firings, chosen by hash as a check that B1 leaves them alone |
| `firing` | `exposed` (B1 made a trade), `reroll_only` (B1 rerolled, no trade) or `no_step` |
| `boss_key` | the Ante 8 Boss (the same in both arms of every pair) |
| `control_blinds`, `control_won`, `b1_blinds`, `b1_won`, `win_diff` | blinds beaten and win (1 at 24 blinds) in each arm; `win_diff` = B1 minus control |
| `b1_looks`, `b1_rerolls`, `b1_spend` | B1's shelf evaluations, its rerolls, and the dollars they cost |
| `b1_trades`, `b1_trade_look`, `b1_sold`, `b1_bought` | the B1 trade (0 or 1), whether it came at the `first_look` or `after_reroll`, and the jokers |
| `b1_stop`, `b1_stop_cash`, `b1_stop_next_price` | why B1 stopped (`b1_swap`, `cap5` = 5 scripted rerolls at this shop, RR78's and B1's together, `floor0` = cash below the price of the next reroll), and the cash and next reroll price at its last look. B1 checks `cap5` before cash |
| `control_boss_cash`, `b1_boss_cash`, `control_boss_chips`, `b1_boss_chips` | cash on entering the Ante 8 Boss and the chips scored against it |

**Zero fill.** Every pair not listed here has a win difference of 0 by design (plan section 3, consequence 2). P1 is the
mean over the 1,850 deals of the per-deal mean of the three copies' win differences.

**Check.** `scripts/round28_record.py check` reads only `pairs.csv` and the committed `stage1_readout.json`. It
recomputes P1 (pooled, per block, per copy, with interval, sd, non-zero deals and the sign-flip counts), the flips,
the trades, the stops, the looks, the spend, the boss-entry cash and the bought and sold jokers, and requires each to
equal the readout to 1e-9. At commit: PASS. P1 +0.000180 [-0.000432, +0.000792] over 1,850 deals; flips 2 gained, 1
lost, net +1; trades 21 (7 / 6 / 8); stops cap5 162, floor0 170, b1_swap 21.
