# Round 28 (B1) data and cost facts from the recorded Round 27 games

21 Nov 2026. These are facts only, with no plan. No games were played, no code was changed and nothing was committed. One core ran at nice 19.

- **Script:** `notes/decisions/rust_port/round28/facts/data_facts.py`. It writes `data_facts.out` and `floor_stops.tsv` next to itself.
- **Command:** `nice -n 19 ~/.cache/jdvenvs/py-rust023/bin/python notes/decisions/rust_port/round28/facts/data_facts.py`. It takes about 10 s.
- **Built-in assertions:** 51 / 66 wins, 198 firings (60 / 52 / 86 by copy), stop reasons 113 / 73 / 6 / 3 / 3, 113 floor stops (40 / 28 / 45), 81 deals, 28 won, and played-only floor stops. If any of these numbers changes, the script fails.
- **Recorded games:** `data/round27_rr78_966000/` (Stage B, deals 966000-966599). `C` is the control `LH2RRAOa4`. `T` is the treatment world `LH2RR78AOa4`, zero-filled as the README describes.
- **Raw outputs:** `~/personal_projects/balatro_rl/archive/round27/` (Round 27) and `archive/shop25/` (Linux timing).
- **Path correction:** the brief names `jobs/round27/out/identity_linux`. The Linux identity output is now at `archive/round27/out/identity_linux`, and `jobs/round27/` holds only `run`. The `chunks.tsv` outputs under `jobs/round27/from_mac/` are now at `archive/round27/from_mac/`.
- **References:** "out Qn" means a section of `data_facts.out`.

## Definitions and checks (out "0", "Q1")

- **Exit-23 firing:** the T `rr_log.csv` rows at `blinds_done` 23, grouped by (copy, deal, visit). The last `kind == eval` row of each group summarises the firing.
  - The `firing_*` columns repeat on every row of a firing. This was asserted.
  - The number of reroll rows equals `firing_rerolls`.
- **Win:** blinds == 24. This equals `runs.csv` `won` on all 3,600 games.
- **Vouchers:** T has no voucher events in any copy.
- **Interest cap and floor:** every RR reroll row has `interest_cap` 25 and `floor` 25. The floor is therefore $25 throughout.
- **Next reroll price at a stop:**
  - If the firing rerolled: the last logged RR `price` + 1.
  - If it did not: 5 + the agent's paid rerolls in that shop visit (`events.csv`), or $0 if Chaos the Clown is held and unused. This is the Round 27 facts method.
  - **Check:** on all 98 exit-23 firings with an RR reroll, the derived pre-firing price equals the first logged RR price.
  - **Check:** the floor-stop condition `cash - next price < 25` holds on 113 of 113 floor stops.
  - No floor stop holds Chaos.

## 1. The pilot population

**Firings.** 198 T games reach exit 23 (blinds >= 23), and every one has an exit-23 firing (60 / 52 / 86 by copy). All 198 are **played** games in `fill.csv`. None is a control fill.

| Stop reason (last eval row) | copy 1 | copy 2 | copy 3 | total | won |
|---|---|---|---|---|---|
| `floor` | 40 | 28 | 45 | **113** | 28 |
| `cash_joker` | 19 | 16 | 38 | 73 | 35 |
| `swap` | 1 | 4 | 1 | 6 | 3 |
| `cap5` | 0 | 3 | 0 | 3 | 0 |
| `outcome` | 0 | 1 | 2 | 3 | 0 |

**Floor stops.**
- There are 113 on **81 deals**: 53 deals with one copy, 24 with two and 4 with three.
- They are 85 lost and 28 won.
- All 113 are `played` in `fill.csv` (chunks B01-B12, 2-23 per chunk).
- **The control on the same pairs:** the C game won 23 of these 113 pairs. T and C differ on 9 of them: T won and C lost on 7, and T lost and C won on 2. All 9 T games had RR78 rerolls or swaps at exits 18-22, before exit 23 (out "Q1", lines "T != C"). The B1 pilot's control is therefore the recorded T game, not C.

**Raw-out files.**
- Every played T game is in `archive/round27/from_mac/B??_treatment/ckpt/shop13c_s{c}+ov2_LH2RR78AOa4_part{p}of4.jsonl`: 625 games, the same set as `fill.csv` `played`.
- For all 198 exit-23 firings, the raw `rr_log` rows at `blinds_done` 23 equal the `data/` rows: 11 fields of the last eval plus the row count.
- `floor_stops.tsv` gives each pair's file in its `raw_file` column.

**`floor_stops.tsv` (113 rows).** The columns are:
- copy, deal, chunk, fill source, raw file;
- final blinds, won (T), control won (C);
- Ante 8 Boss key, outcome, chips, target, chips / target;
- cash at the first eval (k=0), cash at the stop, evaluations, RR rerolls used, headroom to 5;
- last RR price, next price, the agent's paid rerolls that visit, floor;
- `inel_reserve` (last eval, and whether any eval had one), last outcome;
- `held_bull`, `held_bootstraps`, joker count, slots, free slot;
- B1 looks at $0, cash left after them;
- recorded Mac game seconds, raw-row match.

**Checks on the floor stops.**
- **Bull and Bootstraps:** 0 of 113 hold either one, at the first eval and at the last. The `cash_joker` stop comes first, as expected.
- **Jokers and slots:** 109 hold 5 jokers in 5 slots and 4 hold 6 in 6. None has a free slot.
- **Last outcome:** `no_pass` 104, `no_offer` 9.

## 2. Headroom

**Cash at the stop (last eval `dollars`).**
- Median $27, quartiles $26-29, range $7-31, mean $26.7.
- 103 of 113 are at $25-30, and 1 is at $31.
- Nine stops are below $25: $7, 10, 12, 15, 16, 19, 21 and 24 (twice). All nine had no RR reroll: the agent arrived at the exit with less than the floor, so RR stopped before rerolling.
- The firing started at a median of $35 (quartiles $32-38).

**RR rerolls already used in the firing:**

| Rerolls used | 0 | 1 | 2 | 3 |
|---|---|---|---|---|
| Firings | 19 | 45 | 48 | 1 |

That is 94 firings with at least one reroll. Headroom to the cap is 5, 4, 3 or 2 looks.

**Next reroll price:** $5 on 5 firings, $6 on 30, $7 on 75 and $8 on 3. On 45 floor stops the agent had rerolled earlier in the same visit, so the price is above 5 + RR rerolls.

**Extra looks under B1** ($0 floor, total rerolls at most 5 per exit, price +1 each time):

| Extra looks | 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| Floor stops | 3 | 5 | 94 | 11 |

- Mean **3.00**; 339 looks in total.
- Spending everything on looks leaves a median of $3 (quartiles $2-5).
- If $4 / $6 / $8 must stay in hand for a buy after the last look, the mean falls to 2.50 / 2.19 / 2.09 looks.

**Excluded by the reserve.** 39 of 113 last evals excluded at least one pair with `inel_reserve > 0` (pairs excluded: 1-10, 14 of them 5). The count is the same when any eval in the firing is counted. Of these 39, 8 won and 31 lost, and all ended `no_pass`. By boss, the 31 losses with an excluded pair are Acorn 9, Heart 9, Vessel 7, Leaf 5 and Bell 1.

**The 85 exit-23 firings that are not floor stops** (B1 does not touch them):
- **`cash_joker` (73):** all hold Bull (48) or Bootstraps (33). None rerolled. Median cash $134. 35 won.
- **`swap` (6):** 5 on the opening shelf and 1 after the 4th reroll. 3 won.
- **`cap5` (3):** five rerolls, median cash $46. 0 won.
- **`outcome` (3):** all `free_slot` (R does not buy into a free slot; `replacement_rule.py:454` per the Round 27 facts). 0 won.

All 163 exit-23 RR rerolls (out "Q1") are in the floor, cap5 and swap firings.

## 3. Boss mix and near misses (out "Q3")

The boss result is the T game's Ante 8 Boss row (`blinds.csv.gz`, blind 24).

| Ante 8 Boss | Floor stops | Lost | Won | Losses' chips / target, q25 / median / q75 | Losses >= 0.5 | >= 0.75 | >= 0.9 |
|---|---|---|---|---|---|---|---|
| Verdant Leaf | 33 | 16 | 17 | 0.44 / 0.67 / 0.85 | 11 | 7 | 3 |
| Crimson Heart | 24 | 24 | 0 | 0.39 / 0.45 / 0.57 | 10 | 0 | 0 |
| Violet Vessel | 24 | 23 | 1 | 0.30 / 0.34 / 0.38 | 3 | 1 | 0 |
| Amber Acorn | 19 | 19 | 0 | 0.10 / 0.18 / 0.39 | 3 | 0 | 0 |
| Cerulean Bell | 13 | 3 | 10 | 0.68 / 0.79 / 0.86 | 3 | 2 | 1 |
| **All** | **113** | **85** | **28** | 0.30 / **0.40** / 0.56 | **30** | **10** | 4 |

- **Wins by boss:** Leaf 17, Bell 10, Vessel 1, Heart 0, Acorn 0.
- **Near misses:** 66 of the 85 losses are Acorn, Heart or Vessel, and only 1 of those (Vessel) reached 0.75. The 19 Leaf and Bell losses hold 9 of the 10 losses at >= 0.75.
- **All 198 exit-23 firings, games (won):** Acorn 43 (4), Bell 34 (25), Heart 37 (5), Leaf 50 (30), Vessel 34 (2).

## 4. Variance for sizing (out "Q4")

**Round 27 Stage B paired win difference**, T - C per deal, mean of 3 copies, 600 deals, from `per_seed.csv`:
- **Discordant (copy, deal) pairs:** 19 of 1,800 (**1.06%**): 17 gains, 2 losses, net +15 (51 to 66 wins).
- **Per-deal difference:** non-zero on 15 deals. Values: +1/3 on 10 deals, +2/3 on 2, +1 on 1, -1/3 on 2.
- **Mean and sd:** +0.833 pp, sd **0.0729** (ddof 1), sd² 0.00531. The descriptive 95% CI is +0.25 to +1.42 pp.
- **Clustering:** sd² / (discordance / 3) = **1.51**. Discordant copies cluster within deals, so the variance is 1.5 times what independent copies would give.
- **Blinds check:** the blinds difference reproduces the README (+0.0494, sd 0.2983).

**How often a late RR action flips a win in Round 27.**
- 416 T pairs had an RR reroll or a swap at Antes 7-8.
- All 19 discordant pairs are among them, a flip rate of **4.57%** per acted pair.
- If every one of the 113 floor-stop pairs acts under B1 and flips at that rate, B1's discordance is 0.0457 x 113 / 1,800 = **0.287%** per pair. Sol r2's illustrative 0.30% is about the same.
- The hard bound is 113 / 1,800 = 6.28%, which is every floor-stop pair flipping. Only the 85 losses can gain and only the 28 wins can lose.
- **Assumption:** B1's flip rate per acted pair equals RR78's. B1's looks come on cheaper money at the boss shop, so the true rate could be lower or higher. Only the pilot measures it.
- A narrower analog, pairs whose first late RR action was at exit 23, has only 5 pairs (1 gain). It is too small to use.

**N80 = 7.85 sd² / effect², in deals (3 copies per deal):**
- (a) Round 27's observed sd², scaled by discordance: sd² = 0.00531 x d / 0.01056. This keeps the 1.51 clustering factor.
- (b) Opus r2's formula: sd² = d / 3, which assumes independent copies.
- "x" marks an effect larger than the discordance, which is impossible.

| d (discordance per pair) | (a) +0.15 / +0.20 / +0.25 / +0.50 pp | (b) +0.15 / +0.20 / +0.25 / +0.50 pp |
|---|---|---|
| 0.25% (Opus r2 at +0.15) | 4,388 / 2,468 / 1,580 / x | 2,907 / 1,635 / 1,047 / x |
| 0.287% (Round 27 acted-pair flip rate x 113/1,800) | **5,032 / 2,831 / 1,812** / x | **3,335 / 1,876 / 1,200** / x |
| 0.30% (Sol r2) | 5,265 / 2,962 / 1,895 / x | 3,489 / 1,962 / 1,256 / x |
| 0.40% (Opus r2 at +0.25) | 7,020 / 3,949 / 2,527 / x | 4,652 / 2,617 / 1,675 / x |
| 0.50% | 8,775 / 4,936 / 3,159 / 790 | 5,815 / 3,271 / 2,093 / 523 |
| 1.26% (20% of 113/1,800, hypothetical) | 22,035 / 12,395 / 7,933 / 1,983 | 14,602 / 8,213 / 5,257 / 1,314 |

- **Unit checks (out "Q4"):** the script reproduces Opus r2's 2,907 (+0.15 pp, 0.25%) and 1,675 (+0.25 pp, 0.4%), and Sol r2's 1,962 (independent) and 5,888 (perfect within-deal correlation) at +0.20 pp, 0.30%.
- **Assumptions:** the effect is net wins per (copy, deal) pair. Discordance scales with the trigger set. Round 27's clustering carries over to (a) but not to (b). A +0.5 pp effect needs d >= 0.5%, which is 9 net wins in 1,800 games out of 113 triggered pairs.

## 5. Cost (out "Q5")

**This box (`scripts/machine.py`):** Linux x86_64, 8 physical cores (16 threads), 14.5 GB, 10.8 GB available, giving **8 workers**.

**Measure.** Each ckpt record's `seconds` is the worker-seconds for one game. Every figure below is labelled with its load.

| Source | Load | All games | Games reaching >= 21 blinds | Games reaching >= 23 blinds |
|---|---|---|---|---|
| Mac, Round 27 panel, LH2RR78AOa4 (100000-100299) | W=12, 36 tasks, full | **98.5** (n 900) | 134.5 (n 118) | 124.0 (n 95) |
| Mac, Round 27 panel, LH2RRAOa4 | full | 100.8 (n 900) | 142.3 | 134.1 |
| Mac, Round 27 Stage B, C (LH2RRAOa4) | W=12, 12 processes | 95.9 (n 1,800) | 125.4 | 118.7 (n 177) |
| Mac, Round 27 Stage B, T played | W=12 | 121.4 (n 625, a late-selected subset) | 115.3 | **111.5** (n 198) |
| Mac, the 113 floor-stop games themselves | W=12 | | | **118.4** mean, sum 13,382 s, max 363 s |
| Linux, shop25 B23-B26, LH2RRAOa4 | W=8, 60 tasks, full | **258.6** (n 600) | 363.0 | **355.6** (n 64) |
| Linux, shop25 B23-B26, LH2RAOa4 | full | 275.4 | 410.2 | 381.3 |
| Linux, Round 27 identity 968000-968019, s1 | **2 processes** (`--chunks 1` x 2 arms), low load | 173.5 C / 183.6 T (n 20 each) | 110 / 173 (n 3-4) | |

**Load and wall-time factors.**
- **Linux identity run:** played 10:37-11:38 SGT, 20 Nov (02:37-03:38Z). It ran as 2 processes, not 8: 7,142 game-seconds / 2 = 60 min against 61 min of wall time. Its 174-184 s per game is a low-load figure. shop25's W=8 chunks average 258.6 s per game, about 1.5 times as much, but on different deals.
- **Linux to Mac per-game ratio** (shop25 Linux at W=8 / Round 27 Mac C): **3.00** for games reaching >= 23 blinds, 2.70 for all games.
- **Linux chunk spread:** the four shop25 Linux chunks average 273, 272, 238 and 285 s per game (both arms). B26's log shows only 6.9 GB available at its start, so the box was not idle. Linux figures below therefore carry about +/-10%.
- RR78 costs no more than RR per game. On the panel, LH2RR78AOa4 is 98.5 s against 100.8 s for LH2RRAOa4.
- **Wall-time factors** (wall / (game-seconds / W)):
  - Mac panels: 1.09-1.11.
  - Linux shop25 chunks: 1.04-1.09 (B23 178 min, B24 182 min, B25 161 min).
  - Mac single 50-deal chunk B01: 1.19 for the control and 1.49 for the 48-game treatment half (tail).
  - Round 27 Stage B as a whole, 15:10-23:20 SGT, 20 Nov (07:10-15:20Z): **1.42**. This includes the list commits and pulls between halves.

**(i) Linux replay of the 113 floor-stop pairs under B1, plus the same 113 pairs as unchanged-RR78 reruns: 226 whole games.**
- **Assumption:** each replay plays the whole game from the deal start through the Ante 8 Boss. Whether a saved state can be restored at exit 23 is a code fact (`code_facts.md`).
- **Ideal:** 226 x 356 s = 80,400 game-seconds / 8 = **2.8 h**. The 356 s is the shop25 Linux mean for games reaching 23 blinds. Scaling the 113 games' Mac seconds by the 3.00 ratio gives the same number, because that ratio is built from the same mean and the 113 games' Mac mean (118.4 s) is close to the Mac C mean (118.7 s). It is one estimate, not two.
- **Task granularity (simulated):** 6 jobs (3 copies x 2 arms) and 8 workers, with tasks handed out in order as `rust_shop_panel.py` does.

| `--chunks` | 1 | 2 | 4 | 6 | 8 | 12 |
|---|---|---|---|---|---|---|
| Wall time (h) | 4.6 | 3.9 | 3.1 | 3.2 | **3.0** | 3.0 |

  So `--chunks 8` or more gives **about 3 h (2.7-3.4 h with the +/-10% chunk spread)**. The longest single game is about 18 min on Linux.
- **The Mac instead:** about 0.7 h at W=12.

**(ii) Fresh stage, per 100 deals.**
- **Assumptions:** the control is LH2RR78AOa4 on every (copy, deal). The treatment B1 plays only the pairs whose control floor-stops at exit 23, which is 113 / 600 = **18.8 pairs per 100 deals** (6.3% of pairs). It also plays a skip sample at Round 27's rate of 48 per 600 deals = 8 pairs per 100 deals. Treatment games are whole games.
- **Mac (W=12):**
  - Control: 300 x 98.5 s.
  - Treatment: 18.8 x 111.5 + 8 x 98.5 s.
  - Total 32,400 game-seconds, which is **0.83 h per 100 deals** at x1.10 and 1.07 h at Round 27's pipeline factor 1.42.
- **Linux (W=8):**
  - Control: 300 x 258.6 s.
  - Treatment: 18.8 x 355.6 + 8 x 258.6 s.
  - Total 86,300 game-seconds, which is **3.15 h per 100 deals** at x1.05 (about 2.8-3.5 h with the chunk spread).

| Fresh deals | Mac at x1.10 | Mac at x1.42 (Round 27 pipeline) | Linux at x1.05 |
|---|---|---|---|
| 600 | 5.0 h | 6.4 h | 18.9 h |
| 1,700 | 14.0 h | 18.1 h | 53.5 h |
| 1,960 | 16.2 h | 20.9 h | 61.7 h |
| 2,900 | 23.9 h | 30.9 h | 91.3 h |
| 3,000 | 24.8 h | 32.0 h | 94.4 h |

- **Assumptions:** the Linux full-game figure is shop25's LH2RRAOa4, not LH2RR78AOa4. The Mac panel shows the two cost the same. The Linux figure for games reaching 23 blinds rests on only 64 games.
- **Throughput:** the control is about 92% of the cost, so B1's cheap treatment hardly changes the total.

## 6. Deal blocks at or above 950000 (out "Q6")

**Method.**
- The script ran `git grep` over HEAD, `main`, `jackdaw-rust-upgrade`, `origin/jackdaw-rust-upgrade`, `round27`, `shop26-run`, `shop26-build` and `joker-order-training-plan`. It fails on a git error and prints the match count per ref (2,620-6,641).
- It searched notes, scripts, tests, README, AGENTS and data READMEs, and skipped csv, jsonl, json, gz and html files.
- It also read every `data/*/per_seed.csv` and the guard tuples in the code.
- A second, unfiltered grep (every file type, every ref) covers the proposed blocks.
- I checked the contexts by hand.

| Block | Status and owner |
|---|---|
| 950000-950999 | shop19 fresh AO, spent (`data/shop19_fresh950000`, 1,000 seeds); `voucher_rule.RESERVED` |
| 951000-951799 | shop20, spent (`data/shop20_lh4_951000`); `SHOP20_RESERVED` |
| 951800-951999 | unseen |
| 952000-952449 | shop21 Stage B, spent (`data/shop21_rao_952000`); Round 24 replay `ALLOW` |
| 952450-952999 | `SHOP21_BLOCKS` B guard, never played |
| 953000-959999 | unseen (mentioned only as "unseen" ranges) |
| 960000-960009 | shop19 build smoke, spent (`shop19_check.py` docstring) |
| 961000-961249 | shop22: smoke 961000-961009 and fixtures 961020-961023 spent; identity 961010-961019 reserved, unused; reviewer games 961020-961029; Stage A 961100-961249 spent (`SHOP22_BLOCKS` A) |
| 961250-961999 | unseen |
| 962000-962999 | `SHOP22_BLOCKS` B guard, never played |
| 963000-963059 | shop25 smoke, identity and tests, spent; Round 27 smoke control 963000-963019 (Mac, 20 Nov) |
| 963100-963249 | shop25 Stage A, spent (`SHOP25_BLOCKS` A) |
| 964000-965249 | shop25 Stage B, spent (`data/shop25_rr_964000`); Round 27 Stage A replays (`ROUND27_BLOCKS` A) |
| 965250-965999 | unseen by convention (Round 27 plan) |
| **966000-966599** | **Round 27 Stage B, spent** (`data/round27_rr78_966000`) |
| 966600-967999 | `ROUND27_BLOCKS` B guard, **never played**, but any arm other than LH2RRAOa4 / LH2RR78AOa4 is refused there |
| 968000-968019 | Round 27 Linux identity, spent (copy s1, both arms) |
| 968020-968059 | `ROUND27_BLOCKS` I guard (supplement), never played |
| 968060-969999 | unseen by convention; 969990 and 969999 appear only as unit-test values (`tests/test_shop19_voucher.py`) |
| 970000-970999 | shop19 AOV, spent (`data/shop19_aov970000`); `voucher_rule.RESERVED` covers 970000-971999 |
| 971000-971999 | shop26 C1 evaluation (planned) |
| 972000-972029 | shop26 smoke 972000-972009 and tests 972010-972029, spent (`STAGE_B_DEALS`) |
| 973000-973999 | shop26 C1 extra block (planned) |
| 974000-974999 | unseen (974195 and 974970 are AUC values, not deals) |
| 975000-975029 | shop19 voucher smoke and readout test, spent |
| 976000-976099 | avoid: the disk thread's unrecorded test panel; 976000-976009 and 976010-976029 spent; 976030-976039 allowed to reviewers |
| **976100-979999** | **unseen**; the only mentions are "unseen" ranges (`handoff.md:278`, Round 27 facts Q6, shop26 facts) |
| 980000-986999 | no mention |
| 987654 | a one-off engine check seed (`fastpath.py`) |
| 990001-990012, 990101-990110 | shop13 restore spike; `late_starts.py` default |
| 991232, 999424 | training step numbers, not deals |
| 999999 | test fixture |

**Proposal.**
- **Fresh stage: 977000-979999** (3,000 deals). No code guard and no recorded seed falls in this range.
  - In the filtered text grep, the only hits are the endpoints 977000 and 979999. They appear in mentions of the range as unseen (Round 27 facts Q6).
  - In the unfiltered grep (out "Q6", last lines), every hit is a value, not a deal: training timesteps in `data/training_curves.{csv,json}`, `logs/shop02/*.log` and `site/results_dashboard.html`; one RNG test value "978087" in `native/.../tests/data/g0.json`; and the values in `shop05/facts/curves.csv` and `stage0/deckvalue/out2/*.jsonl` that Round 27 had already classified.
- **Smoke: 976200-976219** (20 deals). It is inside the unseen 976100-976999 and away from the avoid zone 976000-976099.
- **Alternative:** 980000-982999, also with no mention and no guard.
- **Round 27's unplayed 966600-967999 cannot be used** without a code change, because `ROUND27_BLOCKS` B admits only LH2RRAOa4 and LH2RR78AOa4 there and refuses any other arm (`rust_scripted_shop.py:259`).

## Where these numbers differ from the council notes

- **Firings already rerolled:** Opus r2 says "93 of 113 floor stops had already rerolled (45 once, 48 twice, 1 three times)". Those counts sum to **94**, which this script also finds (19 had no reroll). The 93 is an arithmetic slip.
- **Extra looks:** Opus r2's distribution was 1: 2, 2: 6, 3: 88, 4: 17 (mean 3.1, which this script reproduces as 3.06). It assumed $5 for the 19 firings without a reroll. The derived price is $6 on 14 of them, because the agent had rerolled once before the exit. The corrected distribution is **1: 3, 2: 5, 3: 94, 4: 11, mean 3.00**. Opus flagged its figure as an upper estimate, and the correction is small.
- **Discordance:** Opus r2's 0.25% and 0.4% and Sol r2's 0.30% were planning values. The Round 27 acted-pair flip rate gives **0.287%**, inside that range.
- **Variance formula:** Round 27's observed clustering (sd² = 1.51 x d/3) means formula (b), sd² = d/3, understates the deals needed by about a third. At 0.287% and +0.20 pp, (a) gives 2,831 deals and (b) gives 1,876.
- **Mac hours:** Opus r2's 17-30 Mac hours for 1,700-2,900 deals (297 games per hour) match this script's pipeline-factor estimate: 18.1-30.9 h at x1.42. The compute-only estimate is lower, 14.0-23.9 h at x1.10.
- **Confirmed unchanged:** 198 / 113 / 81 / 85 / 28, $27 median cash at the stop, $35 at the start of the firing, 39 with `inel_reserve`, the boss table (all five rows), 10 losses at >= 0.75 and 30 at >= 0.5, the 6 swaps (5 at k=0 and 1 after the 4th reroll), and 163 exit-23 rerolls.

## Surprises

- **Every one of the 113 floor stops has room for at least one more look under B1.** 94 have three. But a look and a buy draw on the same $26-30, so at most about 2 looks leave the price of a cheap joker.
- **The 113 pairs are not identical to the control.** RR78's Ante 7 and earlier Ante 8 actions already decided 9 of them (7 gains, 2 losses against C). The pilot's exact pair must be B1 against the recorded LH2RR78AOa4 game, not against `LH2RRAOa4`.
- **Linux per-game cost for late games is about 3 times the Mac's** (356 s against 112-124 s). The fresh stage is a Mac job: about 3 Linux days for 2,900 deals. The 226-game pilot replay fits in about 3 h on Linux if `--chunks` is at least 4. At `--chunks 1` it takes 4.6 h.
- **The identity_linux figures (174-184 s) are low-load figures.** That run used 2 processes, not 8.

## Addendum (21 Nov 2026, about 03:00 SGT): the Stage A pool, the combined 353 forks, deal blocks, negative cash

This addendum answers the coordinator's follow-up. The same script produces it: out "Addendum", and `floor_stops_stageA.tsv` written next to the script. No games were played and nothing was committed.

**Stage A replays the Stage B code, as a check.** The new section runs one routine on both pools. On Stage B it reproduces every number in sections 1-3: 198 / 113 / 81 / 28, the stop table, cash, looks, the 39 reserve-excluded stops and the boss table.

### A1. The Stage A pool (deals 964000-965249, LH2RR78AOa4, Mac, build 2342c2b9f)

**Inputs.**
- `archive/round27/from_mac/stageA_treatment/results.json` is the primary source. Its `ckpt/` gives the file of each game, its seconds and a row check.
- The control is shop25's recorded LH2RRAOa4 (`data/shop25_rr_964000`).
- The list is `round27/stageA/stageA_treatment.txt`: 398 / 379 / 401 pairs.

**Every game that reaches exit 23 was played.**
- Per copy, the played pairs are all of the eligible pairs (control blinds >= 18: 388 / 369 / 391, none left out) plus 10 skip pairs each.
- No control game that reaches exit 23 sits outside the list.
- All 30 skip games equal their controls in blinds and win. Their control games ended at 15-17 blinds.
- A pair off the list has control blinds below 18. RR78 therefore never reaches an Ante 7-8 exit there, and the game equals the control.
- **Wins over 3,750 pairs:** control 118, treatment world 135.

**Exit-23 firings.** 402 games reach exit 23, and all 402 have a firing (123 / 118 / 161 by copy). They hold 320 RR rerolls.

| Stop reason | by copy | total | won | Notes |
|---|---|---|---|---|
| `floor` | 78 / 76 / 86 | **240** | 68 | |
| `cash_joker` | 32 / 35 / 71 | 138 | 60 | all hold Bull or Bootstraps; median cash $152 |
| `swap` | 8 / 2 / 3 | 13 | 4 | |
| `illegal` | 2 / 2 / 1 | **5** | 2 | all at k=0, median cash $3: the engine's mask did not offer a reroll because cash was below the price |
| `outcome` | 3 / 2 / 0 | 5 | 1 | all `free_slot` |
| `cap5` | 0 / 1 / 0 | 1 | 0 | |

**The 240 floor stops.** They confirm the coordinator's claim.
- **Deals:** 173 (121 with one copy, 37 with two, 15 with three). 68 won, 172 lost.
- **Played and checked:** all 240 were played, and all 240 have raw `results.json` rows equal to the `ckpt` rows.
- **Prices:** the derived price equals the logged price on 201 of 201 firings with a reroll. The floor condition holds on 240 of 240.
- **Control:** it won 56 of these pairs. T won and C lost on 18, and T lost and C won on 6.
- **Bull and Bootstraps:** 0. **Free slots:** 0 (210 hold 5 of 5 jokers, 28 hold 6 of 6, 2 hold 7 of 7). Chaos is held on 2.
- **Cash at the stop:** median $27 (quartiles $26-29), range $6-31, 21 below $25. The firing started at a median of $35.
- **RR rerolls used:** 0: 48, 1: 92, 2: 93, 3: 6, 4: 1.
- **B1 looks at $0 with the cap:** 1: 8, 2: 13, 3: 184, 4: 35, a mean of 3.02. The median left after them is $3, and the mean is 2.23 looks if $6 is kept back.
- **Reserve:** `inel_reserve > 0` on **93** stops, 25 of which won.

| Ante 8 Boss | Stops | Lost | Won | Losses' chips / target, q25 / median / q75 | Losses >= 0.5 | >= 0.75 |
|---|---|---|---|---|---|---|
| Amber Acorn | 72 | 66 | 6 | 0.18 / 0.31 / 0.47 | 16 | 7 |
| Verdant Leaf | 47 | 16 | 31 | 0.47 / 0.72 / 0.81 | 11 | 8 |
| Violet Vessel | 44 | 44 | 0 | 0.27 / 0.34 / 0.45 | 7 | 1 |
| Crimson Heart | 39 | 35 | 4 | 0.51 / 0.58 / 0.75 | 27 | 10 |
| Cerulean Bell | 38 | 11 | 27 | 0.65 / 0.75 / 0.89 | 9 | 6 |
| **All** | **240** | **172** | **68** | 0.27 / 0.43 / 0.63 | 70 | **32** |

- **Differs from Stage B:** Stage A has proportionally more near misses: 32 of 172 losses reach 0.75, against 10 of 85 in Stage B. They include 10 Heart and 7 Acorn losses.
- **Timing:** the Stage A floor-stop games took a mean of 127 s on the Mac. The Mac was also running another of the owner's jobs during Stage A (campaign log row 2026-11-20T06:33Z), so this figure is not used for costs.

### A2. The combined pool: 353 forks

The 353 forks are Stage A 240 plus Stage B 113.
- **Deals and results:** 254 deals (173 + 81, all different deals); **96 won, 257 lost**.
- **Cash and looks:** median cash $27 (quartiles $26-29). Looks under B1: 1: 11, 2: 18, 3: 278, 4: 46, a mean of 3.02.
- **Reserve and holdings:** `inel_reserve > 0` on 132. No fork holds Bull or Bootstraps, and none has a free slot.

| Ante 8 Boss | Forks | Lost | Won | Losses' median chips / target | Losses >= 0.5 | >= 0.75 |
|---|---|---|---|---|---|---|
| Amber Acorn | 91 | 85 | 6 | 0.30 | 19 | 7 |
| Verdant Leaf | 80 | 32 | 48 | 0.69 | 22 | 15 |
| Violet Vessel | 68 | 67 | 1 | 0.34 | 10 | 2 |
| Crimson Heart | 63 | 59 | 4 | 0.56 | 37 | 10 |
| Cerulean Bell | 51 | 14 | 37 | 0.76 | 12 | 8 |
| **All** | **353** | **257** | **96** | 0.41 | 100 | **42** |

**All 600 exit-23 firings by stop reason:** floor 353, cash_joker 211, swap 19, outcome 8, illegal 5, cap5 4.

**The per-deal sizing analog** (treatment world - control, wins, mean of 3 copies):

| | Deals | Discordant pairs (gains / losses) | d | sd | Clustering sd² / (d/3) | Flip rate per acted pair |
|---|---|---|---|---|---|---|
| Stage A | 1,250 | 39 (28 / 11) | 1.04% | 0.0617 | 1.10 | 39 / 855 = 4.56% |
| Stage B | 600 | 19 (17 / 2) | 1.06% | 0.0729 | 1.51 | 19 / 416 = 4.57% |
| Combined | 1,850 | 58 | 1.05% | 0.0655 | **1.23** | 58 / 1,271 = **4.56%** |

- **The flip rate is the same in both blocks.** The combined trigger rate is 353 / 5,550 pairs = 6.36%, so the implied B1 discordance is 4.56% x 6.36% = **0.290%**.
- **N80** at +0.15 / +0.20 / +0.25 pp:
  - (a) with the combined clustering 1.23: **4,160 / 2,340 / 1,498** deals.
  - (b) with sd² = d/3: 3,375 / 1,899 / 1,215 deals.
  - +0.5 pp is impossible (it exceeds d).
- **What this changes:** Stage B's clustering of 1.51 was high. With the combined 1.23, (a) at +0.20 pp falls from 2,831 to 2,340 deals.
- **Assumption, as in section 4:** B1's flip rate per acted pair equals RR78's.
- **Limit of the pilot:** the 353 forks are spent deals, so their exact-pair net flips are the pilot readout. They are not a fresh estimate.

### A3. Deal blocks, rechecked after `git fetch`

**Method.**
- `git fetch origin` was run first; origin/jackdaw-rust-upgrade is at 0f19497d5, the same as this worktree's HEAD.
- The script searched all 35 local branches and origin refs, whole tree and every file type, for any number in 977000-979999 or 976200-976219.

**Result.**
- **Campaign log and `handoff.md`:** 0 matches on any ref.
- **Other files:** every match is a value, not a deal:
  - training `total_timesteps` 978944 in `data/training_curves.{csv,json}`, `site/results_dashboard.html`, `logs/shop02/*.log`, and the old run logs (`logs/run*.log`, `runs_run*.log`) on `origin/backup-2026-11-08`;
  - the RNG test value 978087 in `native/.../g0.json`;
  - the data values in `shop05/facts/curves.csv` and `stage0/deckvalue/out2/*.jsonl`;
  - the "unseen" range mentions in the Round 27 and Round 28 facts.
- **Guards:** no code guard overlaps either block.

**The proposal stands:** fresh stage 977000-979999, smoke 976200-976219.

### A4. Can a reroll leave cash below $0? Yes, with Credit Card

**Engine source.** I read `~/personal_projects/jackdaw-wt/score-api-023/crates/jackdaw-core/src/`. This is the score-api tree the Sol r2 note cites. I did not diff it against the official 0.2.3 wheel.
- **Reroll legality:** a reroll is in the legal list when `free_rerolls > 0 || spend_ok(reroll_cost)` (`legal.rs:185`).
- **`spend_ok`:** `spend_ok(cost) = cost <= 0 || cost <= dollars - bankrupt_at` (`legal.rs:146-148`). The same rule gates buys and boosters.
- **`bankrupt_at`:** starts at 0 (`run.rs:82`). Credit Card subtracts its `extra` from it on add and returns it on removal (`cards.rs:105` and `:182`). Credit Card's `extra` is 20 (`jackdaw-data/src/generated.rs`, center `j_credit_card`).
- **The debit:** `reroll_shop` simply debits the price (`shop.rs:198-204`).

**So:**
- **Without Credit Card**, a legal reroll cannot take cash below $0.
- **With Credit Card**, the mask allows rerolls and buys down to **-$20**.

**The project code.**
- RR's reroll gate is `dollars - reroll_cost >= floor`, checked after the mask's `illegal` check (`replacement_rule.py:1286-1288`).
- R's `unaffordable` test uses `rust_shop_state.spendable_dollars = dollars - bankrupt_at` (`replacement_rule.py:382`, `rust_shop_state.py:234-236`). With Credit Card held, R can therefore already count a buy as affordable below $0.
- The `reserve` test uses raw `dollars` (`replacement_rule.py:384`).

**Consequences for B1.**
- A "$0 floor" written as `dollars - price >= 0` never goes negative.
- A rule written as "any reroll legal in the mask" or "spendable dollars", or a $0 reserve tested on spendable dollars, would allow debt with Credit Card.
- **In the recorded pools:** 2 Stage B floor stops hold Credit Card at exit 23. They are both copies 1 and 2 of deal 966106, at $27-28 against Verdant Leaf; copy 1 won and copy 2 lost. No Stage A floor stop holds it, and 2 Stage A firings of other stop types do.
- The looks counted above assume a hard $0 floor on `dollars`.
