# shop20 facts: does hand-play search have more to give above LH v2, or is board strength the limiter?

Status: complete (Mac job ALLDONE 15 Nov 2026 17:52:39 UTC = 16 Nov 01:52 SGT). Facts only; no recommendation.

- **Agents.** shop13c_s1-s3 finals (+ov2), sha256 164f0d2c / e0a25f7e / 68de30e4, checked by the job
  (`out/models.sha256`). Nothing was trained.
- **Arms.** AO = network hand play + the joker-order shop rule. LH2AO = AO with LH v2 (draws 8, depth 2) replacing the
  network's play/discard from Ante 5. The new arms are in `scripts/rust_scripted_shop.py` (`lh_var`) and
  `scripts/lookahead_hand_rule.py` (`LookaheadHandV2Var`):
  - LH2AOd4 / LH2AOd16: draws 4 / 16.
  - LH2AOa4only: LH at Ante 4 only; the network plays from Ante 5.
  - LH2AOpk / LH2AOpk3: DIAGNOSTIC, never a recorded row (`rust_shop_panel.record` refuses them). The search draws the
    live deck's true next cards, at depth 2 / 3.
  - LH2AOa4 / LH2AOa1 (LH from Ante 4 / 1): smoke only.

  LH2AO, its constants and `config_v2()` are unchanged. The production LH2AO cells' `lh` block is field for field
  that of `data/shop17_confirm910000/.../shop13c_s1+ov2+shopLH2AO/identity.json`, and the AO values sha256 80dadaf8
  matches.
- **Tools.** `scripts/shop20_facts.py` (records, shadow, arms, export) and `tests/test_shop20_arms.py`. Job scripts in
  this folder: `smoke.sh`, `smoke2.sh`, `run.sh`, `records.sh`. Code commit cf993c33. Outputs in `out/` (pulled by git
  from the Mac clone `~/jru/shop20_work/facts/run`, commit 920ad762):
  - `records.{txt,json}`: A1-A3.
  - `shadow.{txt,json}`: A4.
  - `arms.{txt,json}`: Part B.
  - `games/*.csv.gz`: per-cell blinds without boards, the LH logs and the run rows.
  - `results.sha256`: the raw results.json files, which stay on the Mac.
- **Intervals.** "D +x +/- h" is the deal-paired copies-mean difference with a 95% half-width (1.96 sd / sqrt(n
  deals)). It is deal uncertainty for these three fixed copies. Per-blind rates are pooled counts.

## A1. Where LH's gain lands (records, no games; `out/records.txt`)

LH2AO - AO: **+0.382 +/- 0.122** on 910000-910299 (per copy +0.417 / +0.383 / +0.347) and **+0.402 +/- 0.167** on
930000-930149 (+0.300 / +0.407 / +0.500). Both reproduce shop17/shop18.

**First blind where the paired games' outcomes differ.** "Net" is the sum of LH2AO - AO blinds over the deals whose
first difference is at that blind. Pooled over the copies; each row reads 910000 block / 930000 block:

| First difference at | Deals | LH clears it / LH loses it | Net blinds (share of total) |
|---|---|---|---|
| none (same fate) | 618 / 296 | - | 0 |
| Ante 5 Small | 12 / 12 | 7-5 / 9-3 | +16 (5%) / +14 (8%) |
| Ante 5 Big | 36 / 27 | 28-8 / 19-8 | +51 (15%) / +19 (10%) |
| **Ante 5 Boss** | 87 / 44 | 67-20 / 34-10 | **+159 (46%) / +83 (46%)** |
| Ante 6 Small / Big | 17, 28 / 7, 19 | | -2, +8 / +5, +24 |
| **Ante 6 Boss** | 47 / 22 | 34-13 / 15-7 | **+69 (20%) / +29 (16%)** |
| Ante 7 (all slots) | 39 / 18 | | +30 (9%) / +4 (2%) |
| Ante 8 (all slots) | 16 / 5 | | +13 (4%) / +3 (2%) |
| total | 900 / 450 pairs | | +344 / +181 |

- Ante 5 carries 66% / 64% of the net and Boss blinds carry 75% / 65%. The first differences never fall before Ante 5;
  boss keys never differ between the paired games (0 mismatches).
- The Needle (one hand) is the largest single key: first-difference net +36 (11 deals, all won by LH) on 910000 and
  +48 (12 of 12) on 930000. Its clear rate goes from 0.06 to 0.31 (47 / 48 reached) and from 0.15 to 0.59 (26 / 29).
  The Wall does not move: 0.36 to 0.35, and 0.11 to 0.11.

**Clear rate per blind reached** (beaten / reached, AO -> LH2AO, 910000 block; 930000 in `records.txt`):

| Ante | Small | Big | Boss |
|---|---|---|---|
| 4 | 0.996 -> 0.996 | 0.976 -> 0.976 | 0.909 -> 0.909 (no LH) |
| 5 | 0.980 -> 0.983 | 0.916 -> 0.948 | 0.660 -> 0.721 |
| 6 | 0.956 -> 0.972 | 0.846 -> 0.816 | 0.539 -> 0.578 |
| 7 | 0.955 -> 0.962 | 0.735 -> 0.745 | 0.512 -> 0.559 |
| 8 | 1.000 -> 1.000 | 0.844 -> 0.894 | 0.296 -> 0.303 |

Only Ante 5 Small has the same entry state in both arms. Its rate moves 0.980 -> 0.983 (910000) and 0.967 -> 0.983
(930000). Later rows compare different survivor populations, because LH2AO carries weaker boards further. Ante 5
Boss rises by +0.061 / +0.062 in both blocks. Ante 6-8 Boss differences are smaller: +0.038 / +0.047 / +0.006
on 910000 and +0.021 / -0.009 / -0.029 on 930000.

## A2. Losses that end with a discard unused, and the shortfall (`out/records.txt`)

| | AO 910000 | LH2AO 910000 | AO 930000 | LH2AO 930000 |
|---|---|---|---|---|
| lost blinds | 884 | 877 | 443 | 441 |
| ends with >= 1 discard unused | 0.545 | 0.532 | 0.582 | 0.603 |
| same, lost blinds from Ante 5 | 0.594 (400/673) | 0.578 (385/666) | 0.607 | 0.633 |
| chips / target, q25 / median / q75 | 0.578 / 0.776 / 0.895 | 0.504 / 0.724 / 0.862 | 0.565 / 0.749 / 0.901 | 0.510 / 0.684 / 0.834 |
| per-hand factor (target / entry hands / mean hand), median | 1.29 | 1.38 | 1.33 | 1.46 |
| lost blinds at 0.9-1.0 of target | 213 | 163 | 112 | 65 |

Per copy, the unused-discard share in AO is 0.53 / 0.56 / 0.55 (910000) and 0.45 / 0.69 / 0.62 (930000). LH does not
lower the unused-discard share of losses. Its lost blinds sit further from the target (median 0.72 / 0.68 against
0.78 / 0.75). The near misses (0.9-1.0) fall from 213 to 163 and from 112 to 65: LH converts near misses, and the
losses that remain are further short.

**What LH did in LH2AO's lost blinds from Ante 5** (910000: 666 lost blinds; 930000: 354):
- LH searched at least once: 536 (80%) / 289 (82%).
- LH stepped aside at every decision (gate F / J, Stone suppression): 109 (16%) / 50 (14%). Over all these lost
  blinds, LH stepped aside at 758 / 337 decisions.
- LH acted but never searched (no discard left): 21 / 15.
- In 328 / 200 of these lost blinds LH acted and the blind ended with a discard unused. LH's last searched choice was a
  play in all of them. That is forced: a loss that ends with discards left ends on a play. So in these blinds LH's
  search valued playing at least as high as any discard on its last searched decision.

## A3. Where LH's time goes (`out/records.txt`)

A decision is `clear` when LH played and the hand recorded at step + 1 reached the need (no search), `nodisc` when no
discard was left (no search), and `search` otherwise.

| (910000 / 930000) | search | clear | nodisc |
|---|---|---|---|
| decisions | 9,969 / 4,975 | 3,161 / 1,554 | 971 / 381 |
| share of LH seconds | 99.74% / 99.71% | 0.25% / 0.28% | 0.01% |
| seconds per decision | 6.65 / 5.67 | 0.052 / 0.051 | 0.007 / 0.006 |

- **Classifier check against the seconds** (no-search decisions should take under 0.05 s): on 910000, 162 search
  decisions were fast and 60 clear decisions were slow, out of 14,101 (1.6%); on 930000, 131 and 45 of 6,910.
- **LH seconds per game**: 73.8 / 62.9. By ante (910000): Ante 5 31.8, Ante 6 25.0, Ante 7 12.5, Ante 8 4.5.
- **Priced from the logs** (time only; the gain shares are A1's first-difference attribution, not measured arms):
  - *LH at Boss blinds only*: 35% / 35% of LH's seconds. Boss first differences hold 75% / 65% of the net.
  - *LH only when the best play does not clear*: no saving. LH already skips the search there (0.25% of the time). At
    those decisions LH's play still differs from the network's in 1,898 of 3,161 (60%), a different clearing play.
  - *LH from Ante 4*: the AO games average 6.85 / 7.51 Ante 4 hand decisions per game. Priced at Ante 5's 4.5 / 4.0 s
    per decision, that adds 30.7 / 30.4 s per game (+42% / +48%). Measured in B3: LH at Ante 4 adds 19-24 s per game.

## A4. The network against LH on the network's own games (AOS shadow labels; `out/shadow.txt`)

Source: shop18's AOS labels, shop13c_s1-s3 on 941000-941599 / 942000-942599 / 943000-943599 (1,800 games, read in
place). The blind a game was lost at is index `blinds + 1`; this mapping was checked with 0 mismatches. 25,822
labelled decisions, plus 2,128 where LH stepped aside.

**Disagreement**, beaten blinds vs the blind that was lost:

| | action differs (beaten / lost) | kind (play vs discard) differs (beaten / lost) |
|---|---|---|
| all labels | 0.609 / 0.759 | 0.155 / 0.380 |
| without tie and hopeless labels | 0.605 / 0.765 | 0.146 / 0.338 |
| Ante 5 / 6 / 7 / 8, all labels | 0.63-0.60-0.57-0.62 / 0.76-0.77-0.75-0.77 | 0.16-0.15-0.14-0.14 / 0.37-0.39-0.39-0.37 |

**Where they differ** (network / LH, label kind), counts:
- Same kind, different cards:
  - net play / LH play, forced: 4,363.
  - net play / LH play, tie: 3,719.
  - net discard / LH discard, searched: 1,819.
  - net play / LH play, searched: 723.
  - net play / LH play, hopeless: 576.
- Different kind:
  - **net play / LH discard, searched: 2,489.**
  - net discard / LH play: 421 searched, 1,432 tie, 995 hopeless, 229 forced.

**Label kinds by the blind's fate**:

| Label kind | Beaten blinds | Lost blinds |
|---|---|---|
| forced | 6,636 | 1,261 |
| searched | 4,129 | 3,357 |
| tie | 7,987 | 336 |
| hopeless | 129 | 1,987 |

So 29% of the decisions in lost blinds are hopeless: every searched option has value 0.

**LH's own estimate of the clear chance.** The network plays; the value is LH's depth-2, 8-draw reading.

| First decision of each Ante 5+ blind | Lost (1,153) | Beaten (5,634) |
|---|---|---|
| forced: best play clears | 8 | 422 |
| forced: no discard left (no estimate) | 54 | 44 |
| searched: value q25 / median / q75 | **0.016 / 0.30 / 0.80** | 1.0 / 1.0 / 1.0 |
| searched: exactly 0 | 253 (23%) | 92 |
| searched: (0, 0.25) | 262 (24%) | 103 |
| searched: [0.25, 0.75) | 275 (25%) | 298 |
| searched: [0.75, 1) | 176 | 632 |
| searched: exactly 1 | 125 | 4,043 |

LH's highest reading at any decision of a lost blind (n 1,153; 50 had no estimate):

| Highest reading | Lost blinds |
|---|---|
| 0 | 196 |
| (0, 0.1) | 96 |
| [0.1, 0.25) | 102 |
| [0.25, 0.5) | 149 |
| [0.5, 0.75) | 142 |
| [0.75, 1) | 201 |
| 1 | 217 |

A first reading of exactly 0 is not a verdict: 92 of the 345 blinds that LH first read at 0 were beaten by the network
(27%). At the first decision of a lost blind, LH reads a clear chance below 0.25 in 47% of the searched cases (515 / 1,091),
and 0.75 or more in 28% (301). Over the whole blind, 36% (394 / 1,103) never read above 0.25, and 38% (418) read 0.75
or more at some point.

## B. New games on 933000-933149 (`out/arms.txt`)

Deal counts were set by `run.sh`'s rule before any result was read: the time left at each step. The arm sets and deal
counts:
- AO, LH2AO, pk and pk3 on all 150 deals (450 games each).
- d4 and a4only on 933000-933093 (94 deals; the rule allowed 94).
- d16 on 933000-933006 (7 deals). This reads nothing on blinds.

Checks:
- Antes before the arm's start ante are identical to AO in every cell (0 prefix mismatches). LH2AOa4only matches AO
  through Ante 3 (282 / 282 games), and matched LH2AOa4 through Ante 4 in the smoke (5 / 5).
- **The peek predicted the true draws every time**: every check of the cards entering the hand matched the back of the
  snapshot's deck list (for example pk s1 1,786 / 1,786; front 0), in every variant cell.
- LH2AO - AO here: **+0.307 +/- 0.172** (per copy +0.307 / +0.293 / +0.320).

### B1. Search-strength curve (draws 4 / 8 / 16 at depth 2)

| On the same deals | n deals | Arm - LH2AO | Ante 5-8 clear per blind reached (arm / LH2AO / AO) | LH s per game |
|---|---|---|---|---|
| LH2AOd4 (draws 4) | 94 | **+0.067 +/- 0.161** (+0.011 / +0.074 / +0.117) | 0.837 / 0.835 / 0.823 | 15.9 |
| LH2AO (draws 8) | 150 | - | 0.838 / - / 0.825 | 66.5 |
| LH2AOd16 (draws 16) | 7 | +0.238 +/- 0.369 (+0.714 / 0 / 0) | 0.817 / 0.808 / 0.800 (104 blinds) | 222 |

- Halving the draws (8 -> 4) cuts LH's time by 76% and loses nothing measurable: d4 sits at or above LH2AO on every
  copy, and its per-blind clear rate is the same (0.837 vs 0.835).
- Doubling them (8 -> 16) costs 3.3 times the LH time per game. On 7 deals its interval is +/- 0.37, so B1 cannot read
  whether draws 16 beat draws 8.
- Lost-blind shortfall median: d4 0.70, LH2AO 0.72, AO 0.73 (94 deals).

### B2. Hand-play ceiling: LH v2 that peeks at the true draw order (DIAGNOSTIC, never a recorded row)

Same search, same candidates, same rule. Only the draws differ: deterministic, the real next cards. pk and pk3 are
measured points of a peeking player, **not a ceiling**:
- The peek saw a winning line in blinds it then lost (below).
- A 0/1 value ties every option at 0 when no line wins, and the rule then plays where a random-draw search might
  discard.
- The peek does not search wider keep-sets or deeper.

The ceiling for this search model lies above pk / pk3 by an amount these runs do not measure.

| 150 deals | Arm - LH2AO | Arm - AO | Ante 5-8 clear per blind reached | wins / 450 |
|---|---|---|---|---|
| AO | - | - | 0.825 (1,601 / 1,940) | 7 |
| LH2AO | - | +0.307 +/- 0.172 | 0.838 (1,739 / 2,075) | 10 |
| LH2AOpk (peek, depth 2) | **+0.167 +/- 0.141** (+0.227 / +0.093 / +0.180) | +0.473 +/- 0.176 | 0.845 (1,814 / 2,146) | 14 |
| LH2AOpk3 (peek, depth 3) | **+0.244 +/- 0.152** (+0.180 / +0.207 / +0.347) | +0.551 +/- 0.199 | 0.848 (1,849 / 2,180) | 15 |

Boss clear per blind reached, Antes 5 / 6 / 7 / 8:

| Arm | Ante 5 | Ante 6 | Ante 7 | Ante 8 |
|---|---|---|---|---|
| AO | 0.671 | 0.558 | 0.580 | 0.212 |
| LH2AO | 0.699 | 0.619 | 0.562 | 0.238 |
| pk | 0.713 | 0.602 | 0.582 | 0.298 |
| pk3 | 0.732 | 0.614 | 0.552 | 0.312 |

**Lost blinds under perfect draw knowledge**. These are the blinds with an LH decision. "No winning line" means LH's
highest reading over the blind was 0.

| | pk (depth 2) | pk3 (depth 3) |
|---|---|---|
| lost blinds with an LH decision | 280 | 274 |
| no winning line within the search at any decision | **153 (55%)** | **118 (43%)** |
| a winning line was seen at some decision, yet the blind was lost | 101 (36%) | 132 (48%) |
| no estimate (forced, no discard left) | 26 | 24 |

The "no winning line" share falls from 55% to 43% between depth 2 and depth 3, so it has not converged with depth.

**How reliable the peek's readings are.** This joins the first LH row of each Ante 5+ blind (`best_value`; -1 =
forced) with the blind's outcome. Each cell reads pk / pk3, pooled over the copies, from `out/games/*_LH2AOpk{,3}_{lh,blinds}.csv.gz`
(zcat and awk on Linux, no job):

| First reading of the blind | Beaten | Lost | Share lost |
|---|---|---|---|
| a winning line (value 1) | 1,494 / 1,549 | 90 / 116 | 5.7% / 7.0% |
| no line (value 0) | 103 / 85 | 164 / 134 | 61% / 61% |
| forced: the best play's honest score clears | 146 / 146 | 22 / 20 | 13% / 12% |
| forced: no discard left | 16 / 16 | 4 / 4 | |

Over the whole blind:
- A line seen at any decision (value 1 or a forced clear): 1,749 beaten and 126 lost (6.7%) for pk; 1,786 and 155
  (8.0%) for pk3.
- No line at any decision: 10 beaten and 154 lost for pk; 10 and 119 for pk3.

So a 0 at the first decision is often overturned later (39% of those blinds were beaten). A blind with no line at any
decision was beaten 6-8% of the time.

The "seen line, lost" blinds include 22 / 20 where the best play's honest preview cleared at the first decision and the
blind was still lost. So part of the failures is the preview scoring above the real hand. By key, the "first read 1,
lost" blinds for pk are Big 25, Small 10, Serpent 9, Eye 9, Pillar 6, Plant 5, Needle 4, Mouth 4, others 1-3. The
cause is not traced here. Candidates:
- the search assumes it draws as many cards as were played;
- the scoring previews for random effects;
- boss effects (The Serpent, The Eye) the copy does not model.

### B3. LH at Ante 4 only (replaces "from Ante 4 / Ante 1")

Full LH from Ante 4 cost 85 s per game in the smoke and LH from Ante 1 147 s, which the cap could not hold.
LH2AOa4only applies LH at Ante 4 only; the network plays from Ante 5. Its Ante 4 Small is entered exactly as in AO.

| 94 deals (933000-933093) | AO | LH2AOa4only | LH2AO |
|---|---|---|---|
| Ante 4 Small | 0.992 (248/250) | 0.996 (249/250) | as AO |
| Ante 4 Big | 0.968 (240/248) | 0.984 (245/249) | as AO |
| **Ante 4 Boss** | **0.858 (206/240)** | **0.898 (220/245)** | as AO |
| Ante 5-8 clear per blind reached | 0.823 | 0.827 | 0.835 |
| mean blinds | 14.28 | 14.63 | 14.52 |

- **Paired Ante 4 Boss** (same copy and deal; both games reached it): 20 where AO lost and a4only cleared, 7 the
  reverse, 197 both cleared, 14 both lost. Another 9 pairs differ in reaching the blind. Read from
  `out/games/*_{AO,LH2AOa4only}_blinds.csv.gz`.
- a4only - AO: **+0.351 +/- 0.268** (per copy +0.564 / +0.266 / +0.223).
- a4only - LH2AO: +0.103 +/- 0.315.
- LH at Ante 4 costs 19-24 s per game (1,881 Ante 4 LH decisions in 282 games).
- The Ante 4 Boss gain is 14 more clears in about 240 reached. The interval on the mean includes everything that
  follows from a different Ante 4 (money, board, deck). The network plays Antes 5-8 in this arm.

## What the data cannot tell

- **Which option-value readings are right.** LH's values (A4, B2) are its own Monte Carlo or peeked estimates under
  its own continuation (depth 2-3, then greedy playout, limited keep-sets). "Value 0" means no line within that
  search, not that no line exists. A wider or deeper search could find lines the peek arms miss.
- **The d16 point.** 7 deals read +/- 0.37 blinds, so the top of the budget curve is unmeasured; only d4 vs d8 is
  read (+0.067 +/- 0.161).
- **Why peek loses blinds it saw a line for** (B2, 101 / 132): not traced.
- **Board strength directly.** No arm here changes the board. The board-side evidence is indirect: the hopeless share,
  the shortfall of LH's remaining losses, and the peek ceiling.
- **Training.** Nothing here measures whether a trained policy reaches LH or the peek level. LH-like play has not
  transferred by imitation (shop12, shop18).
- **Scope.** All intervals are deal uncertainty for the three fixed shop13c copies, not training-copy spread (shop19:
  s = 0.144). B's per-blind rates after Ante 5 Small compare different survivor populations. The A1 attribution of
  gain to the first differing blind is descriptive: a blind's fate also depends on money and board effects from
  earlier LH play.
- **A4 is pooled only.** `shadow()` counts per copy but does not write the counts, so there are no per-copy A4 numbers.
- **Pricing variants** (A3) gives time. The gain shares come from A1's attribution, not from run arms (except B3).

## Deals spent

- **New this pass:** 933000-933149, all 150 deals.
  - AO, LH2AO, pk, pk3: all 150.
  - d4, a4only: 933000-933093.
  - d16: 933000-933006.
  - Smoke (shop13c_s1 only): 933000-933004 with AO, LH2AO, d16, d4, a4, a1, pk, pk3 and a4only. The smoke printed the
    s1 blinds for these 5 deals before the production deal counts were fixed by the time rule; no count used them.
  - Unit tests: 796020-796029.
- **Read, not played:** 910000-910299 (recorded CSVs), 930000-930149 (shop18 facts results.json), and 941000-941599 /
  942000-942599 / 943000-943599 (shop18 AOS labels).
- No panel deal was read or played.

## Mac wall time

All times UTC (SGT = UTC + 8).
- Smoke 1: 15:06:55-15:14:31, 7.6 min (W = 8).
- Part A analysis: 2 s.
- Smoke 2: games 15:21:03-15:22:09, 1.1 min (W = 10).
- The full test run of the 31 test files that import a changed module: 15:21-17:09, 1 h 48 min, one core. It was
  alone on the Mac from 15:22 to 15:54 and concurrent with production after that.
- Production `run.sh`, given a 110 min budget: 15:54:07-17:52:39, **118.5 min**. The parts:
  - inv1 (AO, LH2AO, pk, pk3, 150 deals): 75.0 min at W = 9.
  - inv2 (d4, a4only, 94 deals): 22.3 min at W = 10.
  - inv3 (d16, 7 deals, 2 chunks): 21.2 min at W = 11. It overran the 763 s it was sized for: 7 deals in 2 chunks per copy
    gave 6 serial jobs of about 3-4 games each for 11 workers, a case the sizing rule (85% use) did not model.
  - Readout: 4 s.
- **Total: about 127 min of game wall time.** Adding the 32 min when only the test run occupied the Mac gives about
  159 min, above the 2.5 h cap.

## Cost per game (worker seconds, production, mean over the three copies)

| Arm | s per game | of which LH |
|---|---|---|
| AO | 4.3 | - |
| LH2AO | 70.8 | 66.5 |
| LH2AOd4 | 20.3 | 15.9 |
| LH2AOd16 | 225 | 222 |
| LH2AOa4only | 25.2 | 20.9 |
| LH2AOpk | 5.3 | 1.1 |
| LH2AOpk3 | 9.1 | 4.8 |
| LH2AOa4, smoke, 5 games | 85 | 81 |
| LH2AOa1, smoke, 5 games | 147 | 143 |

## Tests

At the final arm code (sha256 in `out/smoke/smoke2_status.txt`): 580 passed, 62 skipped, 2 failed
(`out/smoke/pytest_summary.txt`). The two failures are registry assertions about `scripts/reevaluate.py`, which this pass did not change. They were not
rerun at the base commit, so "pre-existing" is inferred, not shown:
- `test_shop10_registry.py::test_trained_version_registry` expects 9 entries in `reevaluate.TRAINED_OBS_VERSION`;
  there are 48.
- `test_shop09_versioning.py::test_trained_version_registry_covers_ov2_models` expects shop12t to be v1; it is
  registered v2.

`scripts/reevaluate.py` is unchanged here. `tests/test_shop20_arms.py` passes: 15 tests, including LH2AO's player and
config unchanged and a4 equal to AO before its first Ante 4 decision.

## C. Coordinator follow-up (16 Nov 2026, no new games)

Checked by the shop20 coordinator against the game files, with awk on Linux and one read-only script on the Mac in
its own clone.
- **Rechecks.** The per-copy means of LH2AO (15.080 / 14.867 / 14.940) and LH2AOpk3 (15.260 / 15.073 / 15.287)
  reproduce. a4only - LH2AO is +0.103 and a4only - AO is +0.351 on 282 paired games. The paired Ante 4 Boss count
  reproduces: 20 saved, 7 reverse, 14 both lost, 197 both cleared.
- **The preview of a clearing play** (`scripts/shop20_preview_check.py`, output `out/preview_check.txt`, peek arms
  only, because only they log `best_score`). The check takes LH decisions that play a hand whose honest preview
  reaches the chips still needed. In those, the real hand fell short in 2.3-3.6% per cell: 15 / 18 / 14 / 14 / 21 / 23
  of about 570-630 per cell. The median real/preview ratio among the short hands is 0.71-0.82. The hand row is
  matched at the decision's step + 1 (checked on deal 933001). That is about 50 short hands per peek arm, against
  101-132 "saw a line, lost" blinds (B2). The two sets were not crossed, so the share of B2's failures that preview
  error explains is not known.
- **Unused discards under peek.** These are lost Ante 5+ blinds, using the highest `best_value` over the blind's LH
  decisions, pooled over the copies.

  | | pk | pk3 |
  |---|---|---|
  | no line, discards left | 153 | 118 |
  | no line, none left | 26 | 24 |
  | line seen, discards left | 93 | 125 |
  | line seen, none left | 8 | 7 |
  | no LH decision recorded | 52 | 57 |

  Most unused-discard losses under peek are blinds where no winning line was found. LH's rule then plays: equal values
  break ties toward play. The rest are "line seen" blinds, whose cause is not traced.
- **Forecast for LH from Ante 4 (arm LH2AOa4) against LH2AO.**
  - Each of the 20 saved Ante 4 Boss games beat a mean 4.35 blinds from Ante 4 Boss on (the Boss included), in a4only,
    where the network plays from Ante 5.
  - Each of the 7 reverse games beat a mean 3.57 blinds from Ante 4 Boss on (the Boss included), in AO.
  - Net: (87 - 25) / 282 = **+0.220** per game. Scaled by 5.92 / 5.58 for LH playing Antes 5-8 (LH2AO's and AO's
    blinds from Ante 4 Boss on, Boss included, given they cleared it, on the same deals), that is **about +0.23**
    (Sol plan r1: scaling only the post-Boss part gives +0.233 too).
  - This is a selected, assumption-based heuristic, not an estimate of the unplayed contrast: outcome-selected
    subgroups, other Ante 4 changes omitted, later LH benefit assumed to carry over to rescued boards. The net flip
    count (13) has a standard error of about 5-6, so the range is roughly **+0.13 to +0.33**, with no declared coverage.
  - a4only was the best-looking of about six variants on this block, so the forecast leans high.
