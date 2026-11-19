# Round 27 (RR78) data facts from the recorded shop25 games

20 Nov 2026. Facts only, no plan. No games were played and no code was changed. One core was used.

- Script: `notes/decisions/rust_port/round27/facts/data_facts.py`. Its full output is `data_facts.out` beside it.
- Command: `~/.cache/jdvenvs/py-rust023/bin/python notes/decisions/rust_port/round27/facts/data_facts.py > notes/decisions/rust_port/round27/facts/data_facts.out`. It runs in about 40 s. pandas is not installed, so the script uses the csv module and numpy.
- Inputs: `data/shop25_rr_964000/shop_baseline/shop13c_s{1,2,3}+ov2+shop{LH2RAOa4,LH2RRAOa4}/` and `data/shop25_rr_964000/per_seed.csv`. Timing comes from the per-game ckpt records of the 26 chunks that `readoutB.txt` lists, under `~/personal_projects/balatro_rl/archive/shop25/`. `B25_linux_965150` is excluded because it FAILED before any game.
- In the tables, "out" means a line of `data_facts.out` (section name).

## Definitions and checks

- **Exit.** An agent shop exit is an `events.csv` row with phase `shop`, action `NextRound` and an empty `rule`. The n-th such row in a game is exit n.
  - Every game has exactly `blinds` exits, or 23 exits for a won game (24 blinds). This holds for all 7,500 games ("0. Definition checks").
- **Ante of an exit.** Exit n comes after blind n is beaten, so it is at `blinds_done` n. Its shop ante is n // 3 + 1.
  - The `ante` column of every NextRound row agrees with that formula (0 mismatches in 6 arm-copies).
  - So Ante k shops are exits 3k-3, 3k-2 and 3k-1. Ante 7 is exits 18-20, and Ante 8 is exits 21-23.
  - **C1 is confirmed.** `rr_log` k=0 rows sit at `blinds_done` 9-11 for Ante 4, 12-14 for Ante 5 and 15-17 for Ante 6, with `visit == blinds_done` on every row.
- **Reaching an exit.** A game has an Ante 7 exit exactly when blinds >= 18, and an Ante 8 exit exactly when blinds >= 21. This is asserted per game.
  - Won games carry `ante` 9 in `runs.csv`, so reach is defined by blinds, not by ante.
- **Proxies at exits 18-23.** These exits have no `rr_log` row, so the values come from other streams. Each proxy was checked against `rr_log` k=0 at the 25,295 Ante 4-6 firings ("0b"):

| Quantity at exit n | Proxy | Agreement with rr_log at Antes 4-6 |
|---|---|---|
| Dollars | `entry_dollars` of blind n+1 (`blinds.csv.gz`) | 100% (22,141 of 22,141 no-swap firings) equal k0 dollars minus RR spend. At Antes 7-8 there is no RR spend, so the proxy is the exit money itself. |
| Jokers held | `ao_firings.n_jokers` at visit n (AO logs every exit from Ante 3) | 100% |
| Joker slots | 5 + negative jokers held (edition in the blind n+1 `entry_board`) | 100% |
| Free slot (`n_jokers < slots`, R's `free_slot`, `replacement_rule.py:454`) | from the two rows above | 100% (786 = 786) |
| Bull or Bootstraps held | keys on the AO `board_before` | 99.3% overall, 100% on no-swap firings |
| Price of the next reroll | $5, plus $1 per paid agent reroll in the visit; $0 if Chaos the Clown is held and unused | 100% (15,191 first RR rerolls) |
| Rerolls RR can afford | loop: `dollars - price >= 25`, price +1 after each reroll, cap 5 | 100% (17,539 no-swap firings that stopped on `floor` or `cap5`) |

- **Interest cap.** It is 25 on all 26,733 RR reroll rows in all three copies. No arm-copy has any voucher event, so the cap stays 25 and the floor is $25. For exits 18-23 this is inferred from the zero voucher events. The events stream does record redemptions when they happen: the shop19 AOV arm's `events.csv` files (`data/shop19_aov970000/shop_baseline/*AOV*/`) hold 1,166-1,299 voucher lines each. Campaign log row 692 also found 0 vouchers redeemed at about 6,000 late visits.

## Q1. Stage A pairs

The Stage A pairs are the LH2RRAOa4 games with at least one Ante 7 exit (out, "Q1"). The list is in `stageA_pairs.tsv` (1,148 rows). Its columns: copy, deal, first_ante7_exit_blinds_done (always 18), the AO step at exit 18, dollars at exit 18, reached_ante8_exit, the number of Ante 7 and Ante 8 exits, final blinds, and won.

| | copy 1 | copy 2 | copy 3 | pooled |
|---|---|---|---|---|
| games with an Ante 7 exit | 388 | 369 | 391 | **1,148** |
| games with an Ante 8 exit | 137 | 133 | 172 | **442** |

- 645 of 1,250 deals have at least one copy with an Ante 7 exit.
- By the number of copies that reach Ante 7: 605 deals have none, 296 have one, 195 have two and 154 have all three.
- No state hash is recorded at exits 18 or later. The last `hash_before` is at an exit of 17 or earlier, and only in firings. A Stage A prefix check up to exit 18 can still compare the recorded `events` (all rows before the 18th NextRound) and blind rows 1-18.

## Q2. Would-be RR78 firings at Antes 7-8, against RR's Antes 4-6

**Only exit 18 is clean.** At exits 19-23, the recorded game had no RR78 spend at the earlier Ante 7 exits. Their dollars and affordable rerolls are therefore upper bounds for the treatment.

Each row covers the RR arm with all three copies pooled (out, "Q2"). At Antes 4-6, dollars and Bull/Bootstraps come from `rr_log` k=0 (before RR spends). At Antes 7-8 they come from the proxies above.

| Exit n | Ante | Exits | Dollars at exit, mean / median | Dollars minus floor, mean | Free slot | Bull or Bootstraps | Full board, no cash joker | Affordable rerolls (eligible exits): mean / share >= 1 / share = 5 | Agent rerolls per exit |
|---|---|---|---|---|---|---|---|---|---|
| 9 | 4 | 3,381 | 38.1 / 40 | 13.1 | 5.1% | 10.4% | 85.0% | 1.98 / 70.8% / 5.6% | 0.28 |
| 18 | 7 | 1,148 | 52.8 / 38 | 27.8 | 0.9% | 25.3% | 73.9% | 1.52 / 83.4% / 2.6% | 0.37 |
| 19 | 7 | 1,104 | 59.5 / 46 | 34.5 | 0.7% | 24.5% | 74.7% | 2.32 / 89.9% / 5.2% | 0.50 |
| 20 | 7 | 871 | 69.0 / 56 | 44.0 | 1.0% | 26.3% | 72.9% | 3.11 / 92.8% / 18.1% | 0.59 |
| 21 | 8 | 442 | 82.2 / 69 | 57.2 | 0.5% | 33.3% | 66.3% | 3.71 / 87.0% / 47.8% | 0.38 |
| 22 | 8 | 433 | 89.0 / 76 | 64.0 | 1.4% | 33.0% | 66.5% | 3.89 / 88.5% / 59.0% | 0.50 |
| 23 | 8 | 373 | 98.2 / 85 | 73.2 | 1.1% | 35.9% | 63.5% | 4.14 / 91.1% / 67.9% | 0.62 |

By ante, same columns:

| Ante | Exits | Dollars mean / median | Free slot | Bull or Bootstraps | Eligible | Affordable rerolls: mean / share >= 1 |
|---|---|---|---|---|---|---|
| 4 | 10,082 | 36.9 / 37 | 4.4% | 12.3% | 83.8% | 1.62 / 74.2% |
| 5 | 8,951 | 39.3 / 37 | 2.8% | 16.2% | 81.4% | 1.37 / 80.2% |
| 6 | 6,262 | 44.6 / 37 | 1.5% | 20.0% | 78.8% | 1.35 / 80.6% |
| 7 | 3,123 | 59.7 / 46 | 0.9% | 25.3% | 73.9% | 2.25 / 88.3% |
| 8 | 1,248 | 89.4 / 76 | 1.0% | 34.0% | 65.5% | 3.90 / 88.8% |

- **Free slot.** About 1% of Ante 7-8 exits have one. R does nothing at those exits, but they are rare, so the free-slot outcome does not block RR78.
- **Bull and Bootstraps.** RR's `cash_joker` stop grows with the ante: 25% of Ante 7 exits and 34% of Ante 8 exits, against 12-20% at Antes 4-6.
  - Ante 7 exits: Bull is held at 468 and Bootstraps at 389. Ante 8 exits: 259 and 224.
  - R still evaluates at these exits, because the k=0 swap does not depend on this stop. Only the rerolls stop.
- **Money.** The RR arm reaches Ante 7 with much less money than the control, because RR spent it at Antes 4-6.
  - Control LH2RAOa4: $103.6 mean at Ante 7 exits and $126.4 at Ante 8 exits. RR arm: $59.7 and $89.4.
  - At exit 18 the RR arm's quartiles are $34 / $38 / $59. For 11.0% of exit-18 exits, no $5 reroll is affordable.
- **Jokers and slots at Ante 7.** Jokers held: 4 at 17 exits, 5 at 2,823, 6 at 277, 7 at 6. Slots: 5 at 2,829 exits, 6 at 288, 7 at 6.
- **Reroll price.** The price at the exit is not $5 (higher, or $0 with Chaos the Clown) at 35-59% of exits, because the agent rerolls 0.37-0.62 times per exit itself. The model above reproduces RR's charged price exactly.

**Antes 4-6 from `rr_log` (the recorded truth), pooled (out, "Q2b"):**

| Ante | Firings | k=0 outcomes | k=0 swap | Rerolls | RR-only swaps (per firing / per reroll) | Stops | k0 dollars, mean | Held Bull or Bootstraps |
|---|---|---|---|---|---|---|---|---|
| 4 | 10,082 | no_pass 74.4%, no_offer 16.1%, swap 5.0%, free_slot 4.4% | 509 (5.0%) | 11,465 | 1,194 (11.8% / 10.4%) | floor 65.4%, swap 16.9%, cash_joker 11.2%, outcome 4.4%, cap5 1.3%, illegal 0.8% | 36.9 | 12.3% |
| 5 | 8,951 | no_pass 78.9%, no_offer 13.7%, swap 4.6%, free_slot 2.8% | 414 (4.6%) | 9,050 | 551 (6.2% / 6.1%) | floor 70.4%, cash_joker 15.2%, swap 10.8%, outcome 2.8% | 39.3 | 16.2% |
| 6 | 6,262 | no_pass 82.3%, no_offer 12.5%, swap 3.8%, free_slot 1.5% | 237 (3.8%) | 6,218 | 249 (4.0% / 4.0%) | floor 70.9%, cash_joker 18.9%, swap 7.8%, outcome 1.5% | 44.6 | 20.0% |

- These reproduce C2: firings, k=0 swap rates, RR-only swaps and floor-stop shares match.
- C2's "money at entry" ($40 / $43 / $48) is `visits.dollars_in` at shop entry. The k0 dollars above are at the exit, after the agent's own purchases.
- Firings with a reroll-eligible k=0 outcome (no_pass or no_offer, without a k=0 swap) make 1.26, 1.09 and 1.05 rerolls each at Antes 4, 5 and 6. The affordability model gives 1.62, 1.37 and 1.35 for the same antes, because swaps, `illegal` and other stops end some loops early.

**Exposure bounds (estimate; out, "Q2c").** Each Stage A game is counted as exposed if at least one of its looks hits, with every look hitting at probability p.
- A look is R's k=0 evaluation or one evaluation after a reroll. An exit gets 0 looks with a free slot. Otherwise it gets 1 (k=0), plus the affordable rerolls when no Bull or Bootstraps is held.
- **Floor:** exit 18 only, the one clean exit.
- **Ceiling:** all Ante 7-8 exits at the recorded money. This overstates the later exits, and it ignores the other stops that cut realised rerolls to about 0.78 of the affordable ones at Antes 4-6.
- The ceiling gives 2.91 looks per Ante 7-8 exit, or 11.1 per Stage A game.

| p per look | Games with a trade, floor (copy 1 / 2 / 3; pooled share of 3,750) | Ceiling (copy 1 / 2 / 3; pooled share) |
|---|---|---|
| 0.04 (Ante 6 rate) | 35 / 30 / 29; 2.5% | 133 / 120 / 120; 9.9% |
| 0.025 | 22 / 19 / 18; 1.6% | 93 / 83 / 83; 6.9% |

C2's 80-110 games per copy sits inside these bounds, toward the ceiling. The hit rate per reroll fell from 10% to 4% between Antes 4 and 6, so a lower p at Antes 7-8 is plausible.

## Q3. Reach, losses and wins (RR arm)

Source: `runs.csv`. The lost blind's slot comes from the last `blinds.csv.gz` row, which is asserted `lost` at blind_no = blinds + 1 (out, "Q3").

| | Reach A5 | Reach A6 | Reach A7 | Reach A8 | Losses at A4 / A5 / A6 / A7 / A8 | Wins |
|---|---|---|---|---|---|---|
| copy 1 | 1,034 | 759 | 388 | 137 | 92 / 275 / 371 / 251 / 103 | 34 |
| copy 2 | 1,040 | 733 | 369 | 133 | 107 / 307 / 364 / 236 / 103 | 30 |
| copy 3 | 992 | 709 | 391 | 172 | 116 / 283 / 318 / 219 / 118 | 54 |
| pooled | 3,066 | 2,201 | 1,148 | 442 | 315 / 865 / 1,053 / 706 / 324 | 118 |

- Losses at Antes 1-3, pooled: 97, 120 and 152. The losses by ante equal `readoutB.txt` for every copy.
- **Ante 7 losses (706):** Small 44 (6.2%), Big 233 (33.0%), Boss 429 (60.8%). The loss share among games that reach Ante 7 is 61.5%.
- **Ante 8 losses (324):** Small 9 (2.8%), Big 60 (18.5%), Boss 255 (78.7%). The loss share among games that reach Ante 8 is 73.3%.

## Q4. Variance for sizing

Source: `per_seed.csv`, which is asserted equal to `runs.csv` for all 7,500 games. P is the deal-mean over the three copies of LH2RRAOa4 minus LH2RAOa4 (out, "Q4"). All sd values use ddof 1.

| Set of deals | n | Mean P | sd(P) |
|---|---|---|---|
| All deals | 1,250 | +0.3664 | **1.6666** (the readout's value; half-width 0.0924) |
| At least one RR-arm copy reaches Ante 7 | 645 | +0.7736 | 1.9013 |
| At least one copy of either arm reaches Ante 7 | 728 | +0.4844 | 2.0276 |
| No RR-arm copy reaches Ante 7 | 605 | -0.0678 | 1.2342 |

- **LH2RRAOa4 deal-mean blinds over the 1,250 deals:** mean 15.650, sd 3.708.
- **RR-arm games that reach Ante 7 (1,148):** blinds mean 20.91, sd 1.84. The remaining range is 0-6 blinds.
- **These sds are not RR78's.** shop25's P on the restricted deals carries the Antes 4-6 effect, because the arms diverged from Ante 4 on.
- **Analog for a later divergence (labelled, a scale only).** Some (copy, deal) pairs reach Ante 7 in both shop25 arms (788 pairs). On those pairs, RR minus RAO has mean +0.069, sd 1.52, and 67.1% are tied.
  - Take, per copy, the difference when both arms reached Ante 7 and 0 otherwise. Its deal-mean has sd 0.438.
  - At that sd the half-width is 0.027 at N = 1,000, 0.024 at N = 1,250 and 0.019 at N = 2,000.
  - The analog covers 788 pairs, but RR78 exposes all 1,148 RR-arm pairs that reach exit 18. Rescaled by sqrt(1,148 / 788) = 1.207 (estimate), the sd is 0.529, with half-widths of 0.033 at N = 1,000, 0.029 at N = 1,250 and 0.023 at N = 2,000.
  - The rescaled value sits at the low end of C2's guess of 0.5-0.7. Stage A measures the real sd.

## Q5. Cost

**Measure.** Each ckpt record's `seconds` is the wall time of `play_seed` for one game in its worker (`rust_shop_panel.py:392`). This is worker-seconds per game. The readout's "worker s/game" is the job's summed seconds divided by n (`shop25_check.py:904`), which is the same quantity.
- **Linux cross-check.** Chunk B23 took 2 h 58 min of wall time at W=8 (`archive/shop25/logs/runner_linux_B23.log`). Its games sum to 82,048 s, and 82,048 / 8 = 2 h 51 min.
- **Mac cross-check.** Chunk B01 took 44 min of wall time (campaign log row 824). Its games sum to 28,722 s, and 28,722 / 12 = 40 min. Mac wall time is therefore about 1.10 x (game-seconds / W).
- **Excluded Mac chunks.** B11 averages 474 s per game and B12 400 s. Both chunks include battery pauses: B11 had a 4 h pause and B12 was paused from 12:05Z to 13:43Z, which is 20:05-21:43 SGT (campaign log rows 856 and 869). They are left out of the typical Mac figures.

Mean seconds per game (out, "Q5"; median in brackets):

| | Mac, typical chunks | Mac, all chunks | Linux (B23-B26) |
|---|---|---|---|
| LH2RRAOa4, all games | 102.9 (94.6), n 2,760 | 144.2 | 258.6 (247.8), n 600 |
| LH2RRAOa4, games reaching Ante 7 | **138.0** (129.6), n 823 | 227.7 | **355.4** (352.9), n 179 |
| LH2RRAOa4, games reaching Ante 8 | 128.3 (113.1), n 320 | | |
| LH2RAOa4, games reaching Ante 7 | 150.4 (141.8), n 731 | 216.0 | 395.2, n 163 |

- RR's own scoring costs 0.34-0.46 s per firing and 0.18-0.21 s per evaluation (`runs.csv` `rr_seconds`).
- RR78 adds about 3.8 firings per Stage A game ((3,123 + 1,248) / 1,148). At Antes 7-8 more rerolls are affordable, so a firing may cost more. The added cost is estimated at 2-5 s per game, under 4%.

**Stage A estimate (labelled).** The treatment replays 1,148 whole games:

| Machine | Calculation | Hours |
|---|---|---|
| Mac, W=12 | 1,148 x (138 + about 4) / 12 = 13,600 s, x 1.10 wall overhead | **about 4.1** |
| Mac, check pairs | 50 pairs x 2 arms x 138 / 12 x 1.10 | about +0.35 |
| Linux, W=8 (for reference; shop26 holds Linux) | 1,148 x 355 / 8 | about 14 |

If the Mac runs at the all-chunks mean, as when paused on battery, Stage A takes about 6 h.

## Q6. Deal blocks

**966000-969999 is unused.**
- **Campaign log.** `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` has no deal number in 966000-969999. This holds for the working copy and for `shop26-run` (901 lines). The uncommitted line in the working copy holds no deal number.
- **Plans and notes.** Every mention in `notes/decisions/rust_port/**` and `handoff.md` calls it unseen or proposes it:
  - shop22 plan: "unseen 961000-969999".
  - shop25 plan, line 265: "unseen 963000-969999".
  - shop26 facts, line 286: "965250-969999" unseen. At line 288 shop26's earlier proposal of 966000-966999 is withdrawn, and shop26 plan section 11 uses other blocks.
  - `handoff.md` line 14 and the Opus r1 note propose 966000-967249 for Round 27.
  - The remaining matches are deal numbers that happen to appear in `shop05/facts/curves.csv` and `stage0/deckvalue/out2/*.jsonl`. They are values in data files, not reservations.
- **Production guards.**
  - `rust_scripted_shop.py`: `SHOP21_BLOCKS` 933150-933299 and 952000-952999, `SHOP22_BLOCKS` 961100-961249 and 962000-962999, `SHOP25_BLOCKS` 963100-963249 and 964000-965249.
  - `voucher_rule.RESERVED` 950000-950999 and 970000-971999. `round24_replay.ALLOW` 952000-952449. `shop26_stage_b.STAGE_B_DEALS` 922000-929999 and 972000-972029.
  - None of them touches 966000-969999.
- **Tests.** `tests/test_shop19_voucher.py:103,125` uses 969999 and 969990 only as deals outside the AOV reservation, in a unit test. No game record exists for them.
- **Refs searched:** the working copy, `main`, `jackdaw-rust-upgrade`, `origin/jackdaw-rust-upgrade`, `shop26-run`, `shop26-build` and `joker-order-training-plan`. The search ran `git grep` for `96[6-9]xxx` over the campaign TSV, `handoff.md`, `notes/decisions/rust_port/`, `scripts/` and `tests/`, excluding csv and jsonl, with no output cut. The shop26 branches add no match beyond those listed above.
- **977000-979999.** Every match in this range is a value inside `shop05/facts/curves.csv` or `stage0/deckvalue/out2/*.jsonl`. None is a deal.

**Every reserved or spent block in 960000-979999** (`handoff.md`, plans, campaign log, guards):

| Block | Owner and status |
|---|---|
| 960000-960009 | spent (`handoff.md:334,378` "Deals spent"; the owner is not named there) |
| 961000-961023 | shop22: smoke 961000-961009 and build fixtures 961020-961023 spent; identity 961010-961019 reserved, unused |
| 961100-961249 | shop22 Stage A, spent |
| 962000-962999 | shop22 Stage B, reserved but unused ("treat as unseen") |
| 963000-963059 | shop25: smoke, identity, tests, supplement |
| 963100-963249 | shop25 Stage A |
| 964000-965249 | shop25 Stage B (amendment A1) |
| 965250-969999 | **unseen** |
| 970000-970999 | shop19 AOV, spent; `voucher_rule.RESERVED` covers 970000-971999 |
| 971000-971999 | shop26 C1 evaluation |
| 972000-972029 | shop26 smoke 972000-972009 and tests 972010-972029 |
| 973000-973999 | shop26 C1 extra block |
| 974000-974999 | unseen |
| 975000-975029 | spent (`handoff.md:334,378` "Deals spent"; the owner is not named there) |
| 976000-976099 | avoid (disk thread's test panel, unrecorded); 976010-976019 shop21 design measurement, spent; 976020-976029 shop21 smoke; 976030-976039 allowed to reviewers, unused |
| 976100-979999 | unseen |

## Q7. Determinism and reproducibility evidence

- **Games without an RR reroll equal their control end to end.** The shop25 Stage B prefix gate (`round25/stageB/validityB.txt:7-9`, code `shop25_check.py:687-731`) checks the deals with no RR reroll. For each such deal, the RR game's rule-free runs row, its blind rows, its full event list and its step count must equal the LH2RAOa4 game. 271, 297 and 404 such deals (972 games), 0 failures. For the 979, 953 and 846 deals with a reroll, the blind rows and events up to the first RR reroll equal the control, again with 0 failures. The firing-match gate compared 2,554, 2,850 and 3,396 firings, with 0 failures.
- **Linux equals Mac (shop25).** The identity check on 963010-963019, copy s1, both arms, compared every stream including `rr_log`, with the timing keys removed. Result: PASS, 20 of 20 games matched, including 10 RR games with 8 reroll-then-scoring firings and 9 post-reroll swaps (`round25/stageA/ID.json`; campaign log row 819, 18 Nov 23:20Z = 19 Nov 07:20 SGT). Stage B mixes Mac and Linux chunks ("engine platforms: ['linux', 'mac']" in `readoutB.txt`).
- **A recorded game replayed later reproduces it.** Round 24 replayed shop21's Stage B copy-1 games (deals 952000-952449) on Linux. The arms of `data/shop21_rao_952000/` are LH2AOa4 and LH2RAOa4, and the row lists `rao_log` among the compared streams, so the replay included the R arm. The replay was **identical** to the Mac's committed records on all 450 deals and every compared stream: rows, blinds, hands, events, rao_log, ao_log, lh_log, game_end and rao_track, with non-timing fields only (campaign log row 784, 18 Nov 10:30Z = 18:30 SGT). On the Mac, the copy-2 and copy-3 replays were identical to their records (rows 788, 791 and 792). This is the evidence that Stage A can replay the recorded LH2RRAOa4 controls instead of playing them again. It covers R, not RR. The campaign log records no later replay of a shop25 game.

## Surprises

- **C2's $63 and $93 (RR arm, shop entry) are means pulled up by a long tail.** At the clean exit 18, the RR arm's median is $38 (mean $52.8, upper quartile $59). Its eligible exits can afford 1.52 rerolls on average, about what RR had at Antes 4-6 (1.35-1.98). The larger budgets at exits 19-23 (2.3-4.1) are upper bounds. Free slots are rare (about 1%) and do not limit R.
- **The cash-joker stop is larger at Antes 7-8**: 25% and 34% of exits, against 12-20% at Antes 4-6.
- **Most Ante 7-8 losses are at the Boss**: 61% and 79%. The Ante 8 Boss is the showdown boss, which R's neutral score does not model.
