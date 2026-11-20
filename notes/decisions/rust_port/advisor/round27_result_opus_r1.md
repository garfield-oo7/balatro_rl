# Round 27 result council, Opus seat, round 1 (20 Nov 2026)

Reviewer: Opus 5.5 (claude-opus-5-5, high), read-only. Question: does the pre-registered verdict HELPS for RR78
(LH2RR78AOa4 - LH2RRAOa4, Stage B, deals 966000-966599) stand?

Inputs read: the frozen plan `round27_plan.md` (sha256 5c21485c..., equal to the `freeze` log row; unchanged since
484c685c0), `round27/stageA/{sizing.json, readoutA.json}`, `round27/stageB/{chunks.tsv, lists/ (all 12 chunks' `Bxx_lists.txt` and
`Bxx_chunk.txt`), readoutB.*, streams_check.{py,txt}, stageB_mac.sh, stageB_linux.sh}`, campaign log rows 905-951, the checker `git show 2342c2b9f:scripts/round27_check.py`
(plus `shop20_check.primary`, `shop22_check.PLATFORM_ENGINES`, and the Round 27 end-of-run summary in
`rust_shop_panel.py` at 2342c2b9f), and the 24 raw outs
`jobs/round27/from_mac/B01_control` ... `B12_treatment` (manifest.json, results.json).

Method: an independent script (no checker import) loaded the 24 raw outs, rebuilt the treatment set from the controls,
recomputed P and the gates I could check without the checker, and the descriptive failure analysis. Scripts in my
scratchpad (`recompute.py`, `verdict.py`, `gates.py`, `desc.py`, `desc2.py`), run at nice 19, one core.

## What I recomputed and whether it matched

| Item | Plan rule | My value | Readout | Match |
|---|---|---|---|---|
| P | per deal copy-mean of zero-filled (T - C) blinds, mean over N | +0.04944 | +0.0494 | yes |
| sd | ddof 1 over 600 deal values | 0.298328 | 0.2983 | yes |
| 95% CI | P +/- 1.96 sd / sqrt(600) | [+0.02557, +0.07332] | [+0.0256, +0.0733] | yes |
| non-zero deals | | 72 | 72 | yes |
| per copy | | +0.0417 +/- 0.0443, +0.0617 +/- 0.0374, +0.0450 +/- 0.0381 | same | yes |
| N | ceil(7.85 x (1.1 x 0.27116)^2 / 0.05^2) = 280 -> 300 -> min 600 | 600 | 600 | yes |
| exposure floor | ceil(min_A_count x N / 2500), min_A_count = 68 (Stage A 68/68/69) | ceil(16.32) = 17 | 17 | yes |
| exposed games | treatment rule swap (any k) at a firing with ante >= 7 | 40 / 30 / 34 | 40 / 30 / 34 | yes, by three independent definitions (rr_log eval outcome swap; rr_track rows; RAO SellJoker events), identical sets |
| verdict | strict: upper < 0 HURTS; lower > 0 and every copy >= floor HELPS | lower +0.0256 > 0; min exposure 30 >= 17 | HELPS | yes |
| wins (secondary) | | 51 -> 66 of 1,800; gained 17 (6/6/5), lost 2 (2/0/0) | same | yes |

The checker's `verdict()` and `route()` implement section 5 exactly (strict inequalities, HURTS whatever the exposure,
INSUFFICIENT EXPOSURE only on a positive interval). `primary()` uses ddof 1. Zero fill is `filled()`: the treatment
game where played, else the control game, so every unplayed pair contributes exactly 0.

## Findings

1. **NOTE: the verdict is computed exactly as the frozen plan says.** Zero fill, deal pairing (copy-mean per deal,
   then mean over 600 deals), ddof 1, strict inequalities and the exposure floor from the sizing record (`sizing.json`
   sha256 01688182... recomputed, equal to the log row; its only commit is 11573f2a1 at 07:07:57Z, before the schedule
   (07:09:45Z) and the first Stage B game (B01 control 07:10Z)) all reproduce. The
   sd_B 0.298328 vs s_plan 0.298271 coincidence is real (I get the same sd from the raw games); it has no role in the
   verdict.

2. **NOTE: the evidence is valid on every point I could test independently.**
   - Completeness: 1,800 control games = 3 copies x 966000-966599, each once, each in its scheduled chunk; 625
     treatment games, each once, each in its chunk; no duplicate (copy, deal) in either arm.
   - Treatment set rebuilt from each chunk's control with the plan's predicate (an `events` row with phase shop,
     action NextRound, empty `rule`, ante 7 or 8): 577 eligible + 48 skip-check pairs (`r27skipB` hash % 10 == 0 among
     ineligible 15-17 blind games) + 0 ineligible pairs at >= 18 blinds = 625. Equals the committed `lists/Bxx.txt`
     union, the treatment manifests' lists and the games played, exactly. 0 eligible pairs below 18 blinds.
   - List hashes: sha256 of each `lists/Bxx.txt` = `chunks.tsv` `list_sha256` = the treatment manifest's
     `file_sha256`, all 12 chunks.
   - One build head and wheel: all 24 manifests `git` 2342c2b9f3bdd293b2734e12015aa1ec6eb0c200, `round27` "B",
     `scorer_overrides` []; every game's identity carries the Mac wheel cded1ff5... (= `PLATFORM_ENGINES["mac"]`); model
     sha256 164f0d2c / e0a25f7e / 68de30e4 = the pins; one gameplay identity per copy per arm across all chunks;
     treatment identity minus `rr78` equals the control's; `rr78.antes` = [4, 5, 6, 7, 8].
   - Skip checks: all 48 identical end to end (events, blinds, hands, game_end, rr_log, lh_log, ao_log; timing keys
     removed).
   - Prefix identity: the 161 eligible pairs where the treatment took no Ante 7-8 step are identical end to end
     (events, blind rows, steps, blinds); the 416 that took a step have equal event lists up to the first Ante 7-8
     rule event. Every Ante 4-6 `rr_log` row of the treatment equals the control's (firing match), and no control game
     has an `rr_log` row or a rule event at Ante 7-8. For all 416 stepped pairs the blind rows with `blind_no <=` the
     first late step's `blinds_done` are equal too (gate 5's blind-row half).
   - Late exits reconcile with the AO firing log in every control game.
   - Streams: `streams_check.txt` PASS (2,425 games, 72 jobs) was run and logged (15:30:49Z) before the readout
     (15:31:30Z). I did not rerun it; my own loads found every game with exactly one `game_end` row.

3. **NOTE: no loophole found.** In both arms: blinds from blind rows equal the runs row for every game; no game above 24;
   every win has 24 and every 24 is a win; no falling ante; 0 dead ends, 0 masked actions. Rule rerolls (treatment
   7,887 rows, control 12,937 rows): 0 with `dollars_after` below the floor, 0 with a debit other than the price; rule
   swaps (treatment 847, of them 118 at Antes 7-8; control 1,477): 0 leave money below R's $25 reserve
   (`dollars_before + sell_value - cost`); in every treatment game the number of `RR`
   events equals its reroll rows. Nothing was trained, so nothing can enter a reward.

4. **NOTE: no outcome was read before the verdict, as far as the committed record shows.** The campaign log rows from
   the sizing record (07:07Z) to the readout (15:31Z) report launch status, chunk completion, gate results and
   control-only counts (treatment-list sizes per copy from `lists-b`), never an arm difference, a mean, a win count or an
   exposure count. All 26 Stage B commits from c1d3a7c1a to 61fb52368 touch only `chunks.tsv`, `lists/Bxx.txt`,
   `Bxx_lists.txt`, `Bxx_chunk.txt`, plus the committer fix (`stageB_linux.sh` and a log row, 8c204e659); all 12
   `_lists.txt` print list sizes and the eligible-below-18 count (0), all 12 `_chunk.txt` print gates and game counts
   only. The dispatchers read only markers, tokens, `pmset` and sha256; the Mac job logs get `rust_shop_panel.py`'s
   Round 27 summary, which prints thresholds, deal counts and seconds per game only (lines 802-809 at 2342c2b9f);
   `streams_check.py` counts stream rows and reads no blinds or wins. The stage-b readout ran once after the stream
   check. N was fixed by the sizing record; no extension. Limit: I cannot see the Mac terminal history; the claim rests
   on the code paths above and the log.

5. **SHOULD-FIX (write-up): copy s1's own interval includes 0.** Copy 1: +0.042 +/- 0.044 (lower -0.003), with 16 games
   that lost blinds against 23 that gained. The pre-registered claim is the pooled deal-paired P, and it holds; the
   write-up must not say "every copy improved significantly". All three per-copy point estimates are positive.

6. **SHOULD-FIX (write-up): wins are a declared descriptive secondary, and thinner than 17 / 2 suggests.** The 17 gained
   wins fall on 13 distinct deals (966111 in all three copies, 966295 and 966352 in two). The paired win difference
   +0.83 pp [+0.25, +1.42] is not a pre-registered test; the write-up says "more wins on these 600 deals", not "a higher
   win rate". The panel row for LH2RR78AOa4 (plan section 10) is the honest place for a headline win rate.

7. **NOTE: the gain comes from the swaps, not the rerolls.** By treatment category (all 625 treated pairs):

   | Treated pairs | n | Sum of blind differences | Games up / down | Wins gained / lost |
   |---|---|---|---|---|
   | executed an Ante 7-8 swap | 104 | +82 | 50 / 8 | 16 / 0 |
   | rerolled at 7-8, no swap | 312 | +7 | 17 / 17 | 1 / 2 |
   | eligible, no 7-8 step | 161 | 0 | 0 / 0 | 0 / 0 |
   | skip check | 48 | 0 | 0 / 0 | 0 / 0 |

   Rerolls without a swap change the game (money and shop RNG) and come out about even. The +89 blinds are carried by 52
   deals with a positive copy-sum against 20 negative; dropping the top 3 / 5 / 10 deals leaves P +0.040 / +0.036 /
   +0.025 with lower ends +0.019 / +0.015 / +0.006 (a descriptive robustness look, not a rule).

8. **NOTE: storage close-out.** The 24 Stage B outs on Linux are uncompressed `results.json` (not yet through
   `finalize_panel.py`), and the descriptive field `rr78.per_copy.rerolled_late` counts firings with a reroll, not games
   (Stage A: 918 for 398 games played). If the write-up quotes it, label it as firings.

9. **NOTE: code binding is checked by head, stage, overrides, wheel and identities.** The manifest records no
   dirty-tree flag; the refusal of dirty gameplay files happens at launch (plan section 4 gate 2, tested in the build).
   Consistent with the frozen gates; mention it only if a later round wants a recorded flag.

No BLOCKING items.

## Route

The route is the pre-registered one (plan section 5, Routes): **HELPS: RR78 replaces RR in the reference shop rule;
LH2RR78AOa4 is the next baseline.** The checker prints it verbatim from `ROUTES[HELPS]`. Plan section 10 then calls for
the 300-seed panel row of LH2RR78AOa4 (descriptive), which I recommend before the write-up's headline.

## Scope statements the write-up must carry

1. HELPS is on the blinds criterion only: +0.049 blinds per game [+0.026, +0.073], about the sizing target (+0.05) and
   at the low end of the forecast (+0.03 to +0.10). It does not establish a higher win rate (plan section 5).
2. It holds for the three fixed shop13c finals (+ov2, obs v2), the LH2 hand player, AO version 1, RR's unchanged
   parameters (floor max(25, interest cap), 5-reroll cap, `cash_joker` stop, one trade per exit), Red Deck White
   Stake, jackdaw 0.2.3 (Rust), on the Mac arm64 wheel only; Linux played no Round 27 verdict game (owner, 06:33Z).
3. Deals 966000-966599 (600 fresh deals), not the 300-seed panel; the panel headline comes from the section 10 row.
4. Zero fill: 1,175 of 1,800 pairs were not replayed; their difference is 0 by construction (plan section 3 item 2),
   checked by 48 skip-check replays and 161 whole-game identities.
5. Stage A (spent deals 964000-965249) only sized Stage B and is never evidence; its D_A +0.033 is descriptive.
6. Copy s1's own interval includes 0 (finding 5); wins are descriptive and clustered by deal (finding 6).
7. The gain comes from executed swaps; rerolls without a swap are neutral on these deals (finding 7).

## Failure analysis and the next lever (descriptive)

Where the games end, all 1,800 pairs per arm (treatment world = zero-filled):

| | Control | RR78 |
|---|---|---|
| wins | 51 | 66 |
| reach Ante 7 / lose there | 577 / 370 (64.1%) | 577 / 349 (60.5%) |
| reach Ante 8 / lose there | 207 / 156 (75.4%) | 228 / 162 (71.1%) |
| money at the first Ante 8 shop, median (pairs reaching Ante 8 in both arms, n 197) | $70 | $40 |

Ante 8 Boss, met / beaten:

| Boss | Control | RR78 |
|---|---|---|
| Verdant Leaf | 45 / 21 | 50 / 30 |
| Cerulean Bell | 32 / 22 | 34 / 25 |
| Crimson Heart | 32 / 3 | 37 / 5 |
| Amber Acorn | 38 / 3 | 43 / 4 |
| Violet Vessel | 30 / 2 | 34 / 2 |

The commonest changes: Ante 7 Boss -> Ante 8 Boss (17 games, +3 blinds each), Ante 7 Big -> Ante 7 Boss (16), Ante 8
Boss -> win (12). 11 of the 17 gained wins had Verdant Leaf as the final boss (Bell 3, Heart 2, Acorn 1); both lost
wins were Leaf (Leaf 21 -> 30 beaten = +11 - 2). Heart, Acorn and Vessel stay near-unbeatable (11 of 114 met beaten
under RR78, 5-14% by boss). At Ante 7, The Wall (1 of 22) and The Needle (3 of 17) are the hardest bosses in both
arms.

Where the swaps paid: late swaps by the shop's blinds done: 18: 41, 19: 29, 20: 22 (Ante 7), 21: 8, 22: 12, 23: 6
(Ante 8). The 18 swaps at the last two Ante 8 shops (22-23), in 17 games, include 9 of the 17 win-gained games. Stop reasons at 7-8
firings: `floor` 1,044 (Ante 7) and 380 (Ante 8), `cash_joker` 405 and 228, swaps 92 and 26. Among pairs that reach Ante 8 in both arms,
RR78's Ante 7 spending lowers the median money at the first Ante 8 shop from $70 to $40, and the floor is the
commonest stop.

Next-lever note (for the council, not a decision):
- **B1** (named in plan section 9): a $0 floor (and no $25 R reserve) at the shop before the Ante 8 Boss, where money
  has no later use. The data point the same way: the floor stops most late firings, and the last Ante 8 shops' swaps
  carry a large share of the gained wins. It needs the saved-shop replay first (entry 64).
- **The showdown bosses** (Heart, Acorn, Vessel; 5-14% beaten) are where most Ante 8 games still die. R's one-hand check
  cannot see them (code facts Q3); a boss-aware score check at Ante 8, which knows the final boss from the ante's start,
  is the lever with the most headroom, and the hardest to build.
- The `cash_joker` stop (Bull or Bootstraps held) blocks rerolls at 633 late firings; whether RR should reroll down
  to a cash-joker-aware floor at Ante 8 is a cheaper variant to size alongside B1.

VERDICT: AGREE
