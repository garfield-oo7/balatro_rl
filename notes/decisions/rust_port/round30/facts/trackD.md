# Round 30 Stage F, Track D readout: F1, F2, F4

Goal: run Track D of the frozen Stage F plan (`notes/decisions/rust_port/round30/facts_plan.md`, sha256
`a3a4c773171c66f6fa008964a60876a0dd85e781b456b2f0004378c0b5d7b545`, checked before any work) and report the gates of
its go-forward rule (section 4.1), so the Round 30 thread can decide whether DC goes to a Stage A plan.

Branch `round30-trackD`, worktree `~/.t3/worktrees/balatro_rl/round30-trackD`. Linux only. No agent game, no game on
the candidate block, no training, nothing under `native/` or in any frozen route, arm or baseline file changed.
Python: `~/.cache/jdvenvs/py-rust023/bin/python` (jackdaw 0.2.3 official manylinux wheel, sha256 `07d093d1...`).

## Result

Every Track D gate passes. Machine-readable: `trackD.json` (`python scripts/round30_trackd.py`).

| Gate (plan section 4.1) | Value | Bar | Result |
|---|---|---|---|
| Pre-read block check, 983000-985999 | 0 unexplained hits, 0 unresolved files | unplayed, unreserved | PASS |
| F1 validity 1: engine = replica | 34,400 of 34,400 cells agree | all | PASS |
| F1 validity 2: shop19 probe records | 12,917 of 12,917 visit entries match; 900 games | all | PASS |
| F1 validity 3: Round 29 Stage B records | 3,000 + 1,282 games, 0 failures, 0 skips, 0 RedeemVoucher | all | PASS |
| Director's Cut share, candidate block | 1,220 of 3,000 deals = 40.67% | at least 25% | PASS |
| F2 items 1-5 (deal 988006) | each item PASS | all | PASS |
| F4 gate value | +0.3956 points (smaller of a +0.3956 and b +0.4883) | at least +0.3 | PASS |

Predicted rerolls per copy on the 1,000 spent deals (the Stage A stop rule's input): **copy 1: 13, copy 2: 13,
copy 3: 25** (51 in all).

The gate rule also needs the honesty ruling (recorded) and the owner told; those are not Track D's to judge.

## Step 1: the pre-read block check (committed first, b978ea0ff)

Command: `scripts/round30_block_scan.py` on each machine, then `python scripts/round30_block_check.py --lo 983000
--hi 985999 --linux ... --mac ...`. Output: `block_check.out`, `block_check.json`.

What was read:
- committed text of all 63 local and remote-tracking refs (`git grep`, csv and json included);
- Linux: the home checkout without `.git` (39,900 text or gzip files, 40.2 GB read decompressed), `~/balatro_backup`
  (6,050 files, 11.4 GB), the systemd user units, and the untracked, ignored and modified files of every T3 worktree
  (376 files);
- Mac: the home (67,810 files, 97.7 GB), `~/balatro_backup` (12,006 files, 4.1 GB), `~/jru` (6,087 files, 7.3 GB).

Each file was searched for any 6-digit number in 983000-985999, any written range overlapping the block, any seed
offset up to 20,000 below it, and block numbers in path names. 783 hits, every one explained by a written rule
(`CLASSES` in the script): file byte counts in finalized.json and disk manifests (63), PPO step and timestep counts
in training logs and curves (282), score lists in the stage0 deck-value outputs (90), older free-block scans and
unseen-block lists that name 980000-986999 as free (44), seed offsets whose game count ends before 983000 (281),
Round 30's own notes naming the block as the candidate (12), third-party library constants in a Mac `.venvs` (9),
and `s_off` stream offsets in old stage3 logs of deals 79xxxx (2). No data, run folder, archive or log names a deal
in the block as played or reserved. The handoff's reservations end at 982499 (Round 29: 980000-982499).

Two Mac files are truncated gzip (`archive/step4_unique/wt_sapi/data/jru/stage3_visits/C3/s791001.jsonl.gz` and
`C2s/s790711.jsonl.gz`). Their readable prefixes (6.2 MB and 8.2 MB) hold snapshots of deals 791001 and 790711 and no
block number (`block_check_resolved.json`). The fallback block was not needed.

## Step 2: F1, the no-play voucher list

**Methods** (`scripts/round30_voucher_list.py`):
- Engine: one continuous stepped game per deal on jackdaw's own code. `Game.new` draws the Ante 1 voucher
  (`run.rs:325`). Each blind is won by one played card after `debug_set("chips")` puts the round score past the
  target (no agent, no hand choice), so each Boss win runs `end_round_final`, which draws the next ante's voucher
  (`round.rs:197`, `pools.rs:283-286` with the `Voucher<ante>` key and its `_resample<it>` keys). Every shop is
  entered and left for real. At each of the 24 visit entries the shop's voucher must equal
  `current_round.voucher` (it did, on every deal).
- Replica: from the seed string alone (pseudohash, the per-key stream advance, LuaJIT TW223, `pseudorandom_element`)
  over the 32 vouchers of `game.lua:592-624` in `order`, with the pool filter of `common_events.lua:1987-2005`:
  not redeemed, `requires` redeemed, not in the shop (`pools.rs:238-244`), not marked used without Showman. In a
  no-play game nothing is redeemed, so the 16 tier-2 vouchers are always unavailable. At both draw points the shop is
  closed (`cardarea.lua:657-659` sets `G.shop_vouchers.cards` to nil, and `Card:remove`, `card.lua:4741-4748`, clears
  the shop voucher's `used_jokers` mark), so the exclusion sets are empty. An unbought voucher can therefore be drawn
  again the next ante; the validation records show such repeats (test `test_known_probe_cell_repeat`, deal 932008,
  Director's Cut at Antes 3 and 4).
- Provenance (`voucher_list_*.json`): engine jackdaw 0.2.3 manylinux wheel sha256
  `07d093d1ec1669cf76fe2cc6966fb33e35671fc591f442737412ffd16f1025a8` (official), crate tag v0.2.3 commit cb8bb1b;
  the cited jackdaw-core and jackdaw-env files are unchanged in the score-api-023 checkout (cb107f4) whose line
  numbers are cited (only `jackdaw-py/src/lib.rs` differs). Replica: Balatro 1.0.1o Lua from `Balatro.exe` sha256
  `0d75fe16...`; script sha256 in the json. Validation records: jackdaw 0.2.3 macOS wheel sha256 `cded1ff5...`
  (each record's `identity.engine`).

Lists: `voucher_list_932000_932299.tsv`, `voucher_list_980000_980999.tsv`, `voucher_list_983000_985999.tsv`
(sha256 9c36d046..., 8530e061..., b4e751e9...). Command: `python scripts/round30_voucher_list.py --deals LO-HI
--workers 6 --out ...`.

**Validity** (`python scripts/round30_f1_validity.py --lists notes/decisions/rust_port/round30/facts --candidate
983000-985999 --shop19 jobs/round30_trackD/shop19_full2`; output `f1.json`):

1. Engine and replica agree on all 34,400 (deal, ante) cells of the three blocks. PASS.
2. The 36 shop19 probe files were copied from the Mac by explicit list; their sha256 equal both the Mac listing and
   `notes/decisions/disk/step5_manifest.tsv.gz`. Exactly the 900 keys (3 copies x 932000-932299), all readable.
   A visit is the recorder's own grouping (shop and pack rows with visit number above 0,
   `shop19_money_facts.py:340`). For all 12,917 visits the entry row is a shop row whose ante and cash equal
   `rows[].visits[]` (ante, `dollars_in`), and its one voucher equals the list. 0 failures. PASS. No game redeemed a
   voucher (0 RedeemVoucher events; every game's end row has no owned voucher).

   Cells checked per ante (distinct deals / copy-deal cells / visits): Ante 1: 300 / 897 / 1,783; Ante 2: 299 / 879
   / 2,621; Ante 3: 297 / 845 / 2,520; Ante 4: 293 / 805 / 2,396; Ante 5: 276 / 678 / 1,930; Ante 6: 194 / 388 /
   1,049; Ante 7: **96 / 168 / 444**; Ante 8: **45 / 62 / 174**. The late antes rest on few cells, as the plan says.
3. Round 29 Stage B records (`archive/round29/out`): each results file's sha256 is the one `readoutB.json` binds;
   exactly the 3,000 control keys of `stageB/control_lists/` and the 1,282 treatment keys of `stageB/lists/` (equal
   to pairs.csv's played pairs), none twice. Every game has row, blind, shop-event and game-end streams; the blind
   sequence runs Ante 1 Small to the last fight with no gap (round29_check `progression_failures` and
   `blind_row_failures`); beaten rows equal the row's blinds; a win ends on the Ante 8 Boss; the game-end record
   agrees (a win reads Ante 9, since the Boss win raises the ante); shop visits equal NextRound events. 74,742 blind
   rows, 70,460 visits, 0 skipped blinds, 0 RedeemVoucher events. PASS. The recorder does write a redemption when one
   happens. Every shop-phase action, the network's (rule "") and a scripted rule's, goes through the one append at
   `rust_scripted_shop.py:1856` (a rule's decision sets `a, rule` at :1626-1627 and falls through to it; read). In
   `data/shop19_aov970000/` that append logged 1,299 / 1,263 / 1,166 RedeemVoucher rows by copy, all with rule AOV,
   so the control exercises the same line a network redemption would take, under a rule label.

**Share.** Director's Cut is offered at some Ante 1-8 on **1,220 of 3,000** candidate deals, **40.67%** (bar 25%).
The independent reference for one voucher among 16 per ante over 8 antes is 1 - (15/16)^8 = 40.33%; Director's Cut
fills 6.32% of cells (1/16 = 6.25%). Cells by ante: 195, 188, 202, 188, 202, 189, 182, 171. The validation block has
119 of 300 deals with an offer, the spent block 386 of 1,000.

## Step 3: F2, the RerollBoss path at engine level

Probe deal **988006**: outside every verdict and reserved block. Before the probe, a scan of both machines for
988000-988999 (same roots) and a `git grep` of every ref for any 988xxx number found no file naming 988006. After the
probe, the full refs scan (numbers, ranges, offsets) over 64 refs found none outside Track D's own outputs
(`f2_probe_deal_check.json`). The only ranges that contain 988006 are deck-value score lists and the shop26 Stage C
search-space line "900000-999999". Its own no-play list
offers Director's Cut at Ante 4, so item 2 redeems the engine's real offer.

Command: `python scripts/round30_f2_probe.py --deal 988006 --lua <vanilla extraction>`; output `f2.json`. Each step
is checked against jackdaw-env's mask (`Game.action_mask`, type flag 21 and the voucher entity mask), against
`legal_actions`, and stepped with `env_step`; a refusal must also leave the state hash unchanged.

1. PASS. `bankrupt_at` 0, no Retcon. At the Ante 1 Boss select with $50 and no Director's Cut: flag 21 off, not in
   `legal_actions`, `env_step(21)` refused. At the Ante 8 Boss select with Director's Cut: $9 refused the same three
   ways; $10 legal (flag on, listed).
2. PASS. In the shop after the Ante 3 Boss (round_resets.ante 4) the offered Director's Cut (cost 10) is redeemed by
   `env_step(12, 0)` with the type flag and its entity mask on: owned, $30 to $20, the shop voucher slot empty.
3. PASS. The reroll takes $10 to $0 and sets `boss_rerolled`. With cash put back to $50, a second reroll in the same
   ante is refused three ways and the cash stays $50.
4. PASS. The shown boss changes from Cerulean Bell to **Verdant Leaf**, the pick of the replica of `get_new_boss`
   (eligible showdown bosses with the least use, Acorn, Heart, Leaf and Vessel at 0 uses with Bell at 1, in key
   order, drawn from the next value of the shared `'boss'` stream). Leaf's use count goes 0 to 1, the stream
   advances, the Boss stays on deck in state Select at Ante 8.
5. PASS. Line by line against the vanilla 1.0.1o Lua (extracted from `Balatro.exe`, sha256 `0d75fe16...`):
   - `button_callbacks.lua:2784-2798` `G.FUNCS.reroll_boss_button`: `(dollars - bankrupt_at) - 10 >= 0` and
     (Retcon, or Director's Cut and not `boss_rerolled`) is `select.rs:132-138` `can_reroll_boss`, which both the
     mask (`legal.rs:258`, `mask.rs:163`) and the step (`action.rs:474-479`) use.
   - `button_callbacks.lua:2800-2853` `G.FUNCS.reroll_boss`: `boss_rerolled = true` (2802) and `ease_dollars(-10)`
     unless from a Boss Tag (2803) are `select.rs:112-116`; `blind_choices.Boss = get_new_boss()` (2820) and the
     tags' `new_blind_choice` pass (2847-2849) are `select.rs:122-129` `reroll_boss_body`. The rest is UI.
   - `common_events.lua:2338-2383` `get_new_boss`: eligibility (2349-2356), least use (2363-2377),
     `pseudorandom_element(eligible, pseudoseed('boss'))` (2379) and the use count (2380) are `select.rs:161-201`.
     `perscribed_bosses` and `G.FORCE_BOSS` (2339-2347) are unused in a normal run.
   The live lockstep vetoes RerollBoss (jackdaw `docs/live.md:261`), so this is engine against Lua source.

**Build items for the DC plan (6-7), not F2 failures.**

6. A scripted-only RerollBoss route. Today `native/crates/balatro_native/src/table.rs:33-34` drops types 21 and 22,
   so neither the network nor any scripted rule can reach it. The route adds RerollBoss outside the network's table
   and mask (the greedy policy's table and mask unchanged), issues it only at blind select with the Boss on deck
   (the engine also allows Small or Big on deck, `action.rs:474-479`), and keeps normal step accounting, cache
   refresh and recording. It changes `native/`, so it needs the clean-clone regression. Smoke: the scripted layer
   buys a real Director's Cut through its table index (ownership set, $10 once, event logged); at Ante 8 with the
   Boss on deck the shown boss changes; after selecting it the blind recorder has the new `blind_key` and its normal
   target; obs v2's blind-effect block (`observation.rs:723-736`: boss flag, mult, debuffs; no boss-key channel)
   matches the new boss.
7. Readers of the boss list and the live boss, and what a rerolled Ante 8 boss does to each:
   - `scripts/boss_list.py` (`--check`, `agreement`) and `round29_check.py boss-list` (`cmd_boss_list`, :1765): a
     rerolled game's recorded Ante 8 Boss key differs from the no-play list, so it counts as `disagree`. The
     diagnostic must allow the logged Ante 8 substitution; the progression, target and win-accounting gates stay.
   - LHF admission and screens (the F fights, `GATED` bosses at Antes 4-7, `round29_check.py:181, 598`): untouched,
     since the reroll happens only at Ante 8 and does not change earlier bosses.
   - `round29_check.py` first-F-fight and per-boss tables (`first_f_by_boss`, `loss_share`, :1050-1066): per-boss
     Ante 8 tables must show the original and the selected boss, with rerolled games apart.
   - The live boss: `Valuation.target = boss_target(raw)` (`rust_scripted_shop.py:575`, `rust_shop_state.py:222-225`,
     the chips of `round_resets.blind_choices.Boss`), read by the shop valuations at `:769` and `:807`. The Ante 8
     shops come before the reroll, so they value against the boss shown before it.

8. Owned-voucher bit: **not done, a deviation from the brief** (descriptive, moves no gate; the thread decides).
   The brief says to do it when the finals are on Linux, and they are
   (`jobs/round29/run/runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/final.zip`, sha256 equal to the Round 29
   records' `model_sha256`), but no recorded obs-v2 decision state of these finals exists on Linux (the Round 29 and
   shop19 records hold no observations, and the observation fixtures are of older engines). Building states would
   mean replaying recorded games, outside Stage F's "no games".

## Step 4: F4, headroom

Command: `python scripts/round30_f4_headroom.py --list notes/decisions/rust_port/round30/facts/voucher_list_980000_980999.tsv`;
outputs `f4.json` and `f4_games.tsv` (one row per game).

World: the 3,000 games of the Round 29 LHF world, read through `round29_record.load` (each results file bound by
`readoutB.json`); each game's blinds and win equal pairs.csv, and its source matches (played or control fill). No
game has a missing visit or blind record.

Ante 8 Boss arrivals and wins (the plan's table, reproduced exactly):

| Boss | (a) LHF world wins / arrivals | loss | (b) Round 27 wins / arrivals | loss |
|---|---|---|---|---|
| Verdant Leaf | 40 / 71 | 0.4366 | 30 / 50 | 0.4000 |
| Cerulean Bell | 36 / 58 | 0.3793 | 25 / 34 | 0.2647 |
| Crimson Heart | 16 / 74 | 0.7838 | 5 / 37 | 0.8649 |
| Amber Acorn | 10 / 78 | 0.8718 | 4 / 43 | 0.9070 |
| Violet Vessel | 3 / 60 | 0.9500 | 2 / 34 | 0.9412 |

Round 27 is the filled LH2RR78AOa4 world of `data/round27_rr78_966000` (1,800 games); all 198 of its Ante 8 Boss
arrivals are played games, none a control fill.

Value per reroll (listed boss's loss minus the equal-weighted mean of the other four): (a) Vessel 0.3321, Acorn
0.2344, Heart 0.1244; (b) Vessel 0.3320, Acorn 0.2893, Heart 0.2367.

Counts:
- Offered Director's Cut at some ante: 1,158 games (386 deals x 3).
- Purchase-qualified (first DC-ante visit with `dollars_in` >= $35): **533** games, **17.77%** of 3,000 (they carry
  the purchase cost and the divergence noise). By copy 186 / 177 / 170. By purchase ante: Ante 2: 2, 3: 94, 4: 160,
  5: 144, 6: 75, 7: 48, 8: 10 (per copy in `f4.json`).
- Purchase-qualified by the game's Ante 8 Boss: Acorn 21, Bell 14, Heart 17, Leaf 19, Vessel 16, no Ante 8 Boss
  reached 446. So 87 buyers reach the Ante 8 Boss, 54 meet a listed boss, 3 of those have less than $20 at its entry.
- Reroll-qualified: **51** games. By copy 13 / 13 / 25. By boss: Vessel 16, Acorn 20, Heart 15. By copy and boss:
  copy 1 Vessel 2, Acorn 6, Heart 5; copy 2 Vessel 4, Acorn 7, Heart 2; copy 3 Vessel 10, Acorn 7, Heart 8. By
  purchase ante: 3: 6, 4: 12, 5: 8, 6: 7, 7: 12, 8: 6. 8 of the 51 won in the baseline anyway.
- Gate: (a) 100 x 11.8666 / 3,000 = **+0.39555 points**; (b) 100 x 14.6482 / 3,000 = +0.48827 points. Gate value =
  the smaller = **+0.3955527** (bar +0.3). PASS.
- Descriptive, sampling spread of (a): on 2,000 deal-level resamples of the world (loss rates and rerolling games
  both re-estimated; seed 20261123) the value has median +0.391 and 2.5-97.5% range +0.228 to +0.587; 13.3% of
  resamples fall below +0.3. The frozen gate is the point value; this only says how firmly it clears the bar.
- Descriptive, the $10-buy version (first DC-ante visit with `dollars_in` >= $10, reroll rule unchanged): 783
  buyers (26.1%), 66 rerolls (19 / 18 / 29 by copy), +0.510 (a) and +0.631 (b) points.

What it does not mean: F4 is a gross scenario under baseline play. It ignores the $10 purchase's cost to later shops
and any change in play after the purchase; 482 of the 533 buyers never reroll and bear only the cost. Copy 3's
predicted rerolls (25) are about twice copies 1 and 2 (13 each), so the Stage A stop rule's per-copy floors differ.
The gate clears +0.3 by 0.096 points on 51 rerolling games; the loss rates behind it rest on 58-78 arrivals per boss.

## Deviations and notes

1. **Deviation (disclosed, no effect on any gate).** Before the step-1 commit, a prototype of the engine method
   printed the Ante 1 no-play voucher of candidate deal 983000 (v_blank) and ran the engine method on validation deal
   932000. No other cell of any block was generated before the commit. The block choice is mechanical and passed.
2. The two scans ran with `round30_block_scan.py` as it was before a refactor that only extracted `scan_buf` for
   the refs scan (same regexes and conditions). The script's sha256 at the scans is therefore not the committed one.
3. F2 cash amounts and the F1 engine method's round score use jackdaw's `debug_set` (a direct field write, the
   snapshot edit the plan allows); no agent acts anywhere.
4. **Deviation: F2 item 8 not done.** The brief's condition (finals on Linux, sha256 checked) holds, but the plan's
   input, recorded obs-v2 decision states of these finals, does not exist; making it needs a replay of recorded
   games, which this run did not do under "no games". Descriptive, no gate; the thread decides.
5. The probe deal's refs check before the probe covered numbers only; the range and offset refs check ran after
   the probe (clean). The prefilter of `refs_scan` now follows `--lo`/`--hi` (it was hard-coded to 983-985, the same
   pattern for the candidate block, so `block_check.json` is unchanged).
6. Reader fixes made during the run, before any result was used: shop19 rows with visit number 0 (probe rows outside
   the shop) and the per-game end row are not visit entries; a won game's game-end ante is 9.

Tests: `tests/test_round30_trackD.py` (8 tests: engine = replica on validation deals, stream state against the
engine snapshot, the pool filter and in-shop resample, no tier-2 voucher in a no-play list, the known probe-cell
repeat, the F4 value rule, the F2 boss replica against the engine's draw) and `tests/test_ao_rule.py`: 19 passed.
Decision trail: `trackD_log.tsv`.
