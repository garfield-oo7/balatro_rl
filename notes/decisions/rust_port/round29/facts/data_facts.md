# Round 29 (LHF) data facts

21 Nov 2026. Read-only, no games. Script `data_facts.py` (stdlib Python, one process, nice 19, about 30 s), output
`data_facts.out`. Each number is **measured** with the out section that prints it, or **inferred**.

Goal: give the LHF plan the numbers it needs from recorded games. LHF lets LH v2 play the face-down-card boss blinds at
Antes 4-7, against the baseline arm LH2RR78AOa4. The plan uses these numbers to size a spent-deal Stage A and a fresh
paired Stage B, and to cost both on the two machines. This note does not design the plan.

## Definitions

- **Baseline worlds.** Three separate worlds of LH2RR78AOa4 games (shop13c_s1-s3 +ov2, greedy), pooled only in a last
  column:
  - **966:** Round 27 Stage B, deals 966000-966599. These are the filled folders in `data/round27_rr78_966000`: 625
    played games and 1,175 control-filled games. The script asserts that every fill equals its control game.
  - **964:** deals 964000-965249. Round 27 Stage A played LH2RR78AOa4 on the 1,148 eligible pairs and on 30 skip
    pairs (`archive/round27/from_mac/stageA_treatment`). Every other pair takes shop25's recorded LH2RRAOa4 game. The
    two arms first differ at an Ante 7 shop. Checked: the Ante 1-6 blind rows equal shop25's on 1,148 of 1,148
    eligible pairs, and the skip pairs equal it end to end on 30 of 30 (out "World checks").
  - **panel:** 100000-100299, `data/jackdaw_0.2.3/shop_baseline/*LH2RR78AOa4` (28 wins of 900).
- **F boss:** The Wheel, The House, The Mark, The Fish (`bl_wheel`, `bl_house`, `bl_mark`, `bl_fish`).
- **Hard boss:** The Wall, The Needle, The Water. **Other boss:** any boss that is neither F nor hard. This is the
  group Opus r1 compared against.
- **Fight:** a `blinds` row with slot Boss. It is lost when the outcome is not `beaten`.
- **Plays and discards:** `hands_played + discards_used`.
- **LH rows of a fight:** `lh_decisions` rows with the same deal, ante and `blind_key`.
- **Pair:** a (copy, deal). An **F pair** has at least one F fight at Ante 4 or later. Its **first F fight** is the
  lowest such ante.
- **Worker-seconds per game:** the ckpt record's `seconds`.

## Q1. F fights reached

**F fights at Antes 4-7, pooled over the 6,450 games (out Q1a):**

| Ante | F fights | F lost | Other fights | Other lost | Plays+discards per F fight | LH rows in F fights |
|---|---|---|---|---|---|---|
| 4 | 1,136 | 11.3% | 3,696 | 4.3% | 3.50 | 0 |
| 5 | 1,035 | 29.5% | 3,262 | 15.5% | 4.65 | 0 |
| 6 | 620 | 45.5% | 2,243 | 31.7% | 5.25 | 0 |
| 7 | 242 | 57.4% | 1,065 | 38.5% | 5.54 | 0 |
| 4-7 | 3,033 | 28.2% | 10,266 | 17.4% | 4.41 | 0 |

- **Plays and discards (measured, Q1a):** F fights hold 9,374 plays and 4,004 discards with **0 LH rows**. Other
  bosses have exactly 1.000 LH row per play or discard.
- **Per world (measured, Q1a):**
  - F fights at Antes 4-7: 966 795, 964 1,835, panel 403.
  - F loss share: 966 26.8%, 964 28.6%, panel 29.0%.
  - Other bosses lost: 18.2%, 17.3%, 16.3%.
- **Hard bosses (measured, Q1a):** lost 42.3% at Antes 4-7 (2,238 fights).
- **By boss (measured, Q1b, pooled, Antes 4-7):**

  | Boss | Fights | Lost | Plays+discards per fight |
  |---|---|---|---|
  | Wheel | 768 | 24.6% | 4.02 |
  | House | 745 | 32.6% | 4.71 |
  | Mark | 775 | 27.0% | 4.30 |
  | Fish | 745 | 28.6% | 4.63 |

  The House is the worst at every ante from 4 to 7 (14.6%, 33.0%, 48.6%, 69.1%).
- **Pairs and deals (measured, Q1c):**

  | World | F pairs | Deals with >= 1 F pair | F pairs per deal | First F at A4 / A5 / A6 / A7 |
  |---|---|---|---|---|
  | 966 | 697 of 1,800 (38.7%) | 282 of 600 (47.0%) | 1.162 | 305 / 224 / 136 / 32 |
  | 964 | 1,581 of 3,750 (42.2%) | 645 of 1,250 (51.6%) | 1.265 | 690 / 546 / 246 / 99 |
  | panel | 360 of 900 (40.0%) | 145 of 300 (48.3%) | 1.200 | 141 / 124 / 59 / 36 |
  | pooled | 2,638 of 6,450 (40.9%) | 1,072 of 2,150 (49.9%) | 1.227 | 1,136 / 894 / 441 / 167 |

  - An F pair has 1.15 F fights on average.
  - Of the deals with an F pair, 654 of 1,072 have all three copies exposed, 258 have two and 160 have one.
- **Acorn, for context (measured, Q1d):** Acorn fights have 6, 9 and 3 LH rows over 322, 838 and 131 plays and
  discards.

## Q2. Boss per deal

- **Sources scanned (measured, Q2a).** The script read every recorded game on these deals: both Round 27 arms, both
  shop25 arms, Stage A and its control reruns, Round 28 stage 1a/1b, and both panel arms. That is 18,652 game
  records.
- **Conflicts: 0 (measured, Q2b).** No (deal, ante) shows two boss keys at Antes 1-8.
- **No repeats (measured, Q2c).** No deal shows the same boss at two antes.
- **Antes 4-7 (measured, Q2c):**

  | World | Deals | All of A4-7 observed | Of those, >= 1 F in A4-7 | Deals with 1 / 2 / 3 / 4 antes unobserved |
  |---|---|---|---|---|
  | 966 | 600 | 262 | 140 (53.4%) | 190 / 105 / 29 / 14 |
  | 964 | 1,250 | 596 | 371 (62.2%) | 388 / 197 / 47 / 22 |
  | panel | 300 | 123 | 76 (61.8%) | 109 / 54 / 10 / 4 |
  | pooled | 2,150 | 981 | 587 (59.8%) | 687 / 356 / 86 / 40 |

- **The 59.8% is biased low (inferred).** F fights are lost more often, so deals with an early F boss reach Ante 7
  less often and are under-represented among fully observed deals.
- **F share by ante (measured, Q2c).** Among observed bosses, the pooled F share is 20.0% at Ante 4, 20.8% at Ante 5,
  17.9% at Ante 6 and 16.5% at Ante 7.
  - It is 0% at Ante 1: no F boss appears there.
  - It is 0% at Ante 8, where the boss is a showdown boss.
- **Independence approximation (inferred, Q2c line):** if the antes were independent, P(>= 1 F in A4-7) = 56.6%.
  This also understates: no deal repeats a boss (0 measured), so an F boss at one ante makes F less likely at the
  others and the antes are negatively dependent. The true share is likely about 57-60% or a little more.
- **F bosses per fully observed deal (measured, Q2c):** 0: 394, 1: 457, 2: 125, 3: 5.

## Q3. Boss rerolls, vouchers, tags, skips

**No evidence of any boss reroll, voucher, tag or skipped blind, in any arm (measured, Q3):**

| Source (games) | Voucher keys or RedeemVoucher | `tag_` keys | Non-contiguous blind rows | Beaten rows != blinds |
|---|---|---|---|---|
| Each of the three LH2RR78AOa4 worlds (1,800 / 3,750 / 900) | 0 | 0 | 0 | 0 |
| 966 LH2RRAOa4 (1,800), shop25 LH2RRAOa4 and LH2RAOa4 (3,750 each), panel LH2RRAOa4 (900) | 0 | 0 | 0 | 0 |
| Raw Stage A (1,178), Stage A rerun (48), Round 28 1a and 1b (388 each) | 0 | 0 | 0 | 0 |
| All 184 panel cells of `data/jackdaw_0.2.3`, own-shop arms included (events only) | 0 | 0 | not read | not read |

**Every recorded dataset's `events.csv` (measured, Q3 "every data/*"):**
- Director's Cut or Retcon was redeemed twice in all the records: `run07_s3+shopB` on panel deals 100142 and 100212
  at Ante 2, in `data/jackdaw_ca0c061`. That is the retired Python engine and a non-LH scripted shop.
- Other voucher redemptions: shop19 AOV 3,728 (whitelisted vouchers, no Director's Cut or Retcon), shop19 fresh 2,
  shop21 2, ca0c061 63.
- Zero redemptions of any voucher in every Rust-engine LH dataset (shop17, shop18, shop20, shop25, Round 27) and in
  all 184 Rust panel cells. No tag key appears anywhere.

- **What the records can show.** `events` holds shop and pack actions only, and `hand_events` is empty.
  `runs.csv` has no skip, tag or voucher column; the only match for the column search is `rr_rerolls`.
- **How a skip would show up.** A skipped blind or a Boss Tag would not appear as an event. Instead, it would break
  the blind rows: every game would need rows 1..n with three slots per ante, and beaten rows equal to `blinds`. That
  holds in every game listed.
- **Actions seen:** BuyCard, NextRound, OpenBooster, PickPackCard, Reroll (shop rerolls), SellJoker, SkipPack and
  UseConsumable. No other action appears.
- **Boss disablers (measured, "F fights with Chicot or Luchador").** No F fight had Chicot on the entry board.
  Luchador was on the board in 2 of 795 (966), 4 of 403 (panel) and 8 of 1,679 (shop25, Antes 4-6).

## Q4. After the first F fight

**Check (measured, Q4a):** a lost first F fight at Ante a always ends the game at 3a-1 blinds (0 violations).

**Pooled, by the first F fight's ante and outcome (measured, Q4a):**

| Ante | Won: n | Won: mean blinds | Won: win share | Lost: n (blinds) | Won minus lost, in blinds |
|---|---|---|---|---|---|
| 4 | 1,008 | 17.43 (sd 3.14) | 3.4% (34) | 128 (11) | +6.43 |
| 5 | 628 | 19.09 (sd 2.52) | 7.0% (44) | 266 (14) | +5.09 |
| 6 | 244 | 21.52 (sd 1.80) | 14.3% (35) | 197 (17) | +4.52 |
| 7 | 70 | 23.26 (sd 0.63) | 34.3% (24) | 97 (20) | +3.26 |

- **The gains are upper bounds for a saved fight (inferred).** A fight that LHF saves is a marginal one. Its game
  likely has a weaker board than the average winner's.
- **Margin (measured, Q4b).** Narrow wins (chips below 1.25 x target) are common:
  - Narrow wins: 557 of 1,008 at Ante 4, 404 of 628 at Ante 5, 176 of 244 at Ante 6, 50 of 70 at Ante 7.
  - Mean blinds after a narrow win: 16.89, 18.48, 21.21 and 23.16. This is 0.1-0.6 below all winners.
  - Wins after a narrow win: 12, 17, 17 and 14.
- **Most losses are close (measured, Q4b).** Lost fights that reached 0.75 x target or more: 83 of 128 at Ante 4, 150
  of 266 at Ante 5, 99 of 197 at Ante 6, 50 of 97 at Ante 7. The median lost fight scored 0.75-0.84 of target.
- **Later F fights (measured, Q4c).** Of the games that won their first F fight, 24.6% (from Ante 4), 17.2% (Ante 5)
  and 11.1% (Ante 6) meet another F fight by Ante 7.

## Q5. Variance for sizing

**Measured paired records (out Q5a).** P = arm A minus arm B in blinds beaten. Each deal's value is the mean over its
3 copies. "Changed" means blinds, steps or `dollars_at_shops` differ.

| Record | Where it diverges | Deals | Mean P | sd(deal mean) | Pairs changed | sd(pair diff), changed only | Corr of copy diffs (mean) | Var ratio |
|---|---|---|---|---|---|---|---|---|
| Round 27 Stage B, RR78 - RR | Ante 7 shop | 600 | +0.049 | 0.298 | 23.1% | 1.025 | +0.028 | 1.07 |
| Round 27 Stage A world, RR78 - RR | Ante 7 shop | 1,250 | +0.033 | 0.271 | 22.8% | 0.963 | +0.011 | 1.02 |
| Panel, RR78 - RR | Ante 7 shop | 300 | +0.036 | 0.235 | 23.2% | 0.800 | +0.045 | 1.09 |
| shop25, RR - R | Ante 4-6 shops | 1,250 | +0.366 | 1.667 | 74.1% | 2.984 | +0.129 | 1.25 |
| shop20, LH2AOa4 - LH2AO | Ante 4 hand play | 800 | +0.160 | 1.109 | 79.7% | 2.096 | +0.030 | 1.05 |

- **Var ratio** is sd(deal mean)² divided by sd(pair)²/3. A value of 1 means the copies act as independent.
- **Do not size from the RR78 rows.** They diverge only from Ante 7, while LHF diverges at Antes 4-7. shop20 is the
  closest analog: a change in hand play from Ante 4.
- **First F fight loss indicator (measured, Q5b):**

  | First F at | n | p(lost) | sd | Same-deal copy pairs | phi |
  |---|---|---|---|---|---|
  | A4 | 1,136 | 0.113 | 0.316 | 1,035 | +0.257 |
  | A5 | 894 | 0.298 | 0.457 | 757 | +0.277 |
  | A6 | 441 | 0.447 | 0.497 | 330 | +0.273 |
  | A7 | 167 | 0.581 | 0.493 | 98 | +0.235 |
  | all | 2,638 | 0.261 | 0.439 | 2,220 | +0.339 |

  - Deal level (pooled): 1,072 deals, 2.46 exposed copies per deal, mean 0.292, sd(deal mean) 0.378.
  - Copies on the same deal lose the same first F fight together more often than chance (phi about +0.26 within an
    ante).
  - Paired discordance between LHF and the baseline cannot be measured from these records.
- **Inferred bound (Q5c).** Assume an F fight fully decorrelates the rest of the game, with no effect.
  - Inputs: var(blinds | first F at A4..A7) = 12.86, 9.89, 6.85, 2.76.
  - Result: sd(deal mean) = 1.67 pooled (1.62-1.70 by world).
  - This is a ceiling, not a forecast. shop20 diverged on 80% of pairs and measured only 1.109.
- **Inferred scenario (Q5d).** The F pairs differ like the changed pairs of a measured record; other pairs differ by
  0; the copies are independent. Pooled, with k = 1.227 F pairs per deal:
  - shop20-like: sd 0.77.
  - shop25-like: sd 1.10.
  - RR78-like: sd 0.38.

## Q6. Cost

**Mac, LH2RR78AOa4, worker-seconds per game (measured, Q6a; build 2342c2b9f, W=12, full load):**

| Final blinds | Panel n | Panel mean (median) | 966 world n | 966 world mean (median) |
|---|---|---|---|---|
| all | 900 | 98.5 (92.3) | 1,800 | 93.9 (89.2) |
| F pair | 360 | 98.1 (88.0) | 697 | 97.6 (89.5) |
| no F pair | 540 | 98.7 (94.0) | 1,103 | 91.6 (87.6) |
| < 12 | 158 | 24.6 (2.6) | 336 | 23.3 (3.2) |
| 12-14 | 180 | 82.7 | 374 | 87.9 |
| 15-17 | 277 | 118.9 | 513 | 112.3 |
| 18-20 | 167 | 126.0 | 349 | 127.1 |
| 21-23 | 90 | 150.7 | 162 | 126.8 |
| 24 | 28 | 82.6 | 66 | 87.0 |

- **The 966 fills' seconds come from their control game.** The control game is the same game (Q6a label).
- **Stage A (measured, Q6a).** 1,178 late games averaged 136.0 s, or 125.0 s for its 697 F pairs. Another owner job
  shared the Mac during Stage A.

**Linux (measured, Q6b; 8 cores, W=8):**
- **Round 28 stage 1a** (388 late games, build 550cda510): 323.3 s per game. Its 237 F pairs averaged 300.8 s.
- **shop25 B23-B26, LH2RRAOa4** (600 full games on 965050-965249; the same play as the baseline before Ante 7):
  258.6 s per game, and 278.6 s for its 253 F pairs. By final blinds: < 12 68.3, 12-14 246.7, 15-17 300.8, 18-20
  350.4, 21-23 384.7.

**Linux / Mac on the same 388 games (measured, Q6c):** **2.70** against the 126 games whose Mac record is from
Stage B, and 2.52 against the 262 whose Mac record is from Stage A (2.58 over all 388). On the same 9,007 LH rows of
the Stage A games it is 2.53.
- **2.70 is the clean figure.** The Mac reproduces its own timing: 209 Stage B games were played identically in both
  halves, and the treatment-half seconds are 0.957 of the control-half seconds (median per game 0.986).
- **Stage A's Mac seconds run about 11% slow.** Its games ending at 18-24 blinds are 1.10-1.12 times the 966 world's
  same buckets. Another owner job shared the Mac then, so the 2.52 understates Linux's cost.
- **Limiter (measured, Q6e):** LH search is 81-88% of game time, so the machine ratio is mostly LH's ratio.

**Wall clock (measured, Q6d):**

| Job | Games | Wall | Game-s / W | Factor | Wall per 100 games |
|---|---|---|---|---|---|
| Mac panel LH2RR78AOa4, W=12 | 900 | 137 min | 123 min | 1.11 | 15 min |
| Mac Round 27 Stage B pipeline, both arms, W=12 (incl. list commits and pulls) | 2,425 | 491 min | 345 min | 1.42 | 20 min |
| Mac Stage A treatment, W=12 (shared Mac) | 1,178 | 237 min | 223 min | 1.06 | 20 min |
| Linux Round 28 stage 1a, W=8, late games | 388 | 285 min | 261 min | 1.09 | 73 min |
| Linux shop25 B23 / B24 / B25, W=8, full games, both arms | 300 each | 178 / 182 / 161 min | | 1.04-1.09 | 54-61 min |

- **Linux full games (inferred).** Mac 98.5 s x 2.70 = 266 s per game, close to shop25's measured 258.6 s for
  LH2RRAOa4. At W=8 with a factor of about 1.07, that is about 57-59 min per 100 full games.

**LH time (measured, Q6e):**
- **Share of game time.** LH is 81% of Mac game seconds (mean share 0.813 panel, 0.815 in the 966 world; median 0.917)
  and 88% on Linux.
- **Per decision, Mac 966 world, other bosses:**

  | Ante | Mean s per decision | Rows on the no-sampling path (`seeds` = 1, about 0.006 s each) |
  |---|---|---|
  | 4 | 3.75 | 37% |
  | 5 | 4.55 | 29% |
  | 6 | 4.89 | 22% |
  | 7 | 4.87 | 19% |

- **The per-decision mix depends on game strength.** Linux stage 1a holds late games only, where 53% of Ante 4 other-
  boss rows take the fast path. That gives a Linux median of 0.02 s there, against 2.34 s in the Mac all-games world.

**Inferred LH cost of playing the F fights (Q6f).** Multiply the F fights' plays and discards by LH v2's mean seconds
per decision at other bosses of the same ante:
- **Mac:** +8.6 to 9.5 s per game, or +22 to 23 s per F pair. That is about +9% of an average game (966 and
  panel; the 964 world is not timed on one machine).
- **Linux:** 2.70 times the Mac figure, about 60-61 s per F pair.
- **Caveat:** an LH that samples hidden cards may cost more per decision than LH v2.

## Q7. Deal blocks at or above 950000

**Method.** The script lists the deal ranges named in the campaign TSV and `handoff.md` (Q7a), the code guards
(Q7b), the recorded seeds in `data/*/per_seed.csv` and `pairs.csv` (Q7c), and the numbers inside candidate blocks in
the committed text of all 36 local and remote-tracking branches (Q7d). Data files and logs are excluded from that
search. The table starts from Round 28's table (`round28/facts/data_facts.md` section 6) and is re-checked against the
TSV rows written since. "Free" means no mention as a deal in the log, the handoff, committed text or `data/`. The
local `jobs/` and `archive/` folders were not scanned for stray outs.

| Block | Deals | Status | Owner or guard |
|---|---|---|---|
| 950000-950999 | 1,000 | spent | shop19 fresh; `voucher_rule.RESERVED` |
| 951000-951799 | 800 | spent | shop20; `SHOP20_RESERVED` |
| 951800-951999 | 200 | free | none |
| 952000-952449 | 450 | spent | shop21 Stage B; `round24_replay.ALLOW` |
| 952450-952999 | 550 | reserved, never played | `SHOP21_BLOCKS` "B" |
| **953000-959999** | **7,000** | **free** | none; text has only the endpoints, "unseen" mentions and 956000 as an R `seed_base` example |
| 960000-960009 | 10 | spent | shop19 build smoke |
| 961000-961249 | 250 | spent in parts (smoke, fixtures, Stage A 961100-961249); 961010-961019 reserved, unused | shop22; `SHOP22_BLOCKS` "A" |
| 961250-961999 | 750 | free | none |
| 962000-962999 | 1,000 | reserved, never played | `SHOP22_BLOCKS` "B" |
| 963000-963059 | 60 | spent | shop25 smoke and tests; Round 27 and Round 28 smokes |
| 963100-963249 | 150 | spent | shop25 Stage A; `SHOP25_BLOCKS` "A" |
| 964000-965249 | 1,250 | spent | shop25 Stage B, Round 27 Stage A, Round 28 Stage 1; `SHOP25_BLOCKS` "B", `ROUND27_BLOCKS` "A" |
| 965250-965999 | 750 | free | none (965990 is a test value in `tests/test_round27.py`) |
| 966000-966599 | 600 | spent | Round 27 Stage B, Round 28 Stage 1 |
| 966600-967999 | 1,400 | reserved, never played | `ROUND27_BLOCKS` "B": admits LH2RRAOa4 and LH2RR78AOa4 only, so a new arm is refused |
| 968000-968019 | 20 | spent | Round 27 Linux identity |
| 968020-968059 | 40 | reserved, never played | `ROUND27_BLOCKS` "I" |
| 968060-969999 | 1,940 | free | none (969990 is a test value) |
| 970000-970999 | 1,000 | spent | shop19 AOV; `voucher_rule.RESERVED` |
| 971000-971999 | 1,000 | reserved, unplayed | shop26 Stage C1 evaluation (planned); `voucher_rule.RESERVED` |
| 972000-972029 | 30 | spent | shop26 smoke and tests; `STAGE_B_DEALS` |
| 973000-973999 | 1,000 | reserved, unplayed | shop26 Stage C1 extra block (planned) |
| 974000-974999 | 1,000 | free | none (974195 and 974970 are AUC values in Round 24 notes) |
| 975000-975029 | 30 | spent | shop19 voucher smoke |
| 976000-976029 | 30 | spent | the disk thread's test panel |
| 976030-976039 | 10 | allowed to reviewers, unused | handoff |
| 976040-976099 | 60 | avoid | the disk thread's zone (Round 28 table) |
| 976100-976199 | 100 | free | none |
| **976200-976219** | **20** | **reserved by Round 28, unspent** | `ROUND28_RESERVED` (Stage 2 smoke) |
| 976220-976999 | 780 | unspent, inside the guard | `ROUND28_RESERVED` |
| **977000-979999** | **3,000** | **reserved by Round 28, unspent** | `ROUND28_RESERVED` (Stage 2 experiment) |
| **980000-986999** | **7,000** | **free** | none; text has only the endpoints in Round 28's facts |

**976200-976219 and 977000-979999 (measured, Q7a-Q7d).**
- No recorded game falls in either block, and the TSV and handoff name them only as Round 28's Stage 2 reservation.
- The other hits are not games: unit-test values in `tests/test_round28.py` (977001-979000), the unrun Stage 2 range
  977000-977600 in Round 28's `sizing.json` (quoted in `README.md` and `round28_result_opus_r1.md`), and 977001 and
  977049 in Sol's Round 28 code review.
- `ROUND28_RESERVED = (976200, 979999)` (`rust_scripted_shop.py:331`) refuses every arm there without a verified
  Round 28 stage-2 admission (`check_round28_deal`, `:372-380`; comment at `:325`). Using the blocks needs an
  amendment of the permission row and a change to that guard, as `handoff.md` says.

**Other free blocks of 3,000 or more:** 953000-959999 and 980000-986999 (7,000 each, no guard). The local `origin/*`
heads equal the remote heads (`git ls-remote`, read-only).

## Where these numbers differ from the council notes

- **Reproduced exactly (Q1a, Q1c, Q1d):** Opus r1's 795 of 4,360 F fights (305/279/169/42) and Sol r2's 3,522 plays
  and discards with 0 LH rows, 697 pairs and 282 deals. Also shop25 LH2RRAOa4's 74/690 and 451/1,143 F, 88/2,109 and
  925/3,689 other, and 7,999 plays and discards.
- **"About half of all deals have at least one F boss at Antes 4-7" (Opus r1, estimate).** Measured, the share is
  higher:
  - 59.8% of fully observed deals have one, and that figure is biased low.
  - The independence approximation gives 56.6%.
  - Deals with a recorded F pair are 49.9%. Those are deals where some copy got there, not deals that have an F boss.
- **"About 3x the worker-seconds on Linux" (Opus r1), and Round 28's "about 3 times".** On identical games the ratio
  is **2.70** against cleanly timed Mac records, and 2.52 against Stage A's slowed ones (Q6c). Round 28's figure
  compared different games.
- **"+3 to +5 later blinds per saved game" (Opus r1).** The measured gap between winners and losers is +6.4, +5.1,
  +4.5 and +3.3 at Antes 4-7 (Q4a). These are upper bounds. Saved fights are marginal, and narrow winners do about
  0.1-0.6 blinds worse than all winners.
- **"sd of deal-mean differences about 0.8-1.1, from shop20" (Opus r1).** shop20 measured 1.109 with 80% of pairs
  changed (Q5a). With only F pairs changed (1.23 per deal), a shop20-like spread gives about 0.77 (inferred, Q5d).
- **Sol r2's 18-35 Mac hours for 1,300-2,500 deals with all controls.** A unit check (inferred, from Q6a/Q6d) gives
  about the same:
  - Per 100 deals: 300 control games x 93.9 s, plus 116 F-pair games x (97.6 + 22) s.
  - That is about 42,000 worker-seconds, or 58 min at W=12.
  - With the 1.11 to 1.42 wall factors, that is 65-83 min per 100 deals.
  - For 1,300-2,500 deals, that is 14-35 h.

## Surprises

- **The F loss gap is large at every ante (Q1a).** F fights lose 11.3% against 4.3% at Ante 4, and 57.4% against
  38.5% at Ante 7. The House is worst everywhere.
- **Lost F fights are mostly close.** 65% of lost Ante 4 first-F fights scored at least 0.75 x target (Q4b).
- **Copies cluster on the first F fight's outcome.** phi is about +0.26 within an ante (Q5b). Yet in every paired
  record the copy differences in blinds are close to independent (var ratio 1.02-1.25, Q5a).
- **Cost does not rise with the final ante.** Mac games that end at 24 blinds take 83-87 s, less than games that end
  at 15-23 (Q6a). Strong boards clear blinds with fewer, cheaper LH decisions. The no-sampling path is 49% of Ante 4
  Small/Big rows.
- **LH is over 80% of game time (Q6e).** So any extra LH work in F fights scales the cost almost one for one.
- **Ante 7 F share is low in the 966 block.** It is 10.7% (28 of 262), against 18.3% (964) and 20.3% (panel) (Q2c).
  That is about 3 binomial sd. Sampling noise or selection by which deals reach Ante 7 (inferred).
- **No arm in the 184 Rust panel cells ever redeemed a voucher (Q3).** Across every recorded dataset, Director's
  Cut appears twice, both in the retired Python engine's `run07_s3+shopB` at Ante 2. No LH arm has ever redeemed any
  voucher.
