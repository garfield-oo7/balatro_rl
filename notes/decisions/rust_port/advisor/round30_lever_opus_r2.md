# Round 30 choice of lever: Opus seat, council round 2 (Opus 5.5, high)

Written 23 Nov 2026 for `notes/decisions/rust_port/round30/lever_brief_r2.md` (sha256 d186e277...). I hold the Opus seat
in this round but did not write the round 1 Opus note; I judged it on its merits. Read-only: no games, no training, no
code edits. **(recomputed)** marks my own pass over the raw Round 29 Stage B outs
(`/home/lostcase/personal_projects/balatro_rl/archive/round29/out/B??_{control,treatment}/ckpt/*.jsonl.gz`). Scratch
scripts: `/tmp/round30_lever_opus/r2_check.py`, `r2_own.py`, `r2_cash.py`.

"LHF world" means the baseline the round is measured against, LHF2RR78AOa4. It is built the way Sol built it: the
treatment game where LHF played, and the control game for the plan's control fills, joined on
`data/round29_lhf_980000/pairs.csv`. All 3,000 outcomes match the committed pairs. "Control world" means the 3,000
LH2RR78AOa4 control games.

## Answer in short

1. **Sol's records study alone: I DISAGREE.** A merged Round 30, option (c) below, has my AGREE. Option (c) is one
   facts stage on Linux that checks DC's feasibility and runs Sol's Ante 7-8 trace side by side. A rule frozen in
   advance decides what goes forward. DC may enter its spent-deal Stage A without waiting for the trace.
2. **Option (c)**, because it has the best expected win gain per Mac hour and the lowest risk of a round with no win
   reading. The reasons follow.
3. I recomputed Sol's late-loss counts, the Round 29 and RR78 deal-level standard deviations, and the worker seconds.
   All of them match. The two numbers my answer rests on also hold in the LHF world: the Ante 8 boss table, and the
   value of a reroll if every game owned the voucher (1.58 points). Director's Cut **availability** I could not
   confirm from records. It remains a 1-in-16 model until F1.
4. **DC is honest**, subject to the five checkable conditions under "Ruling on honesty".

## Objections to (a), Sol's study alone

1. **It skips the one late-game factor in the records that works like a randomized trial.** The deal fixes the boss
   (`round29/stageB/secondaries.md:48`, file, via round 1), so the boss is independent of how strong the deck is. In the LHF world, the
   Ante 8 Boss is won 40/71 times against Verdant Leaf and 36/58 against Cerulean Bell, but only 16/74 against Crimson
   Heart, 10/78 against Amber Acorn and 3/60 against Violet Vessel **(recomputed)**. A trace that starts from outcomes
   can show where games end. It cannot show what a change would do, and Sol's note says so itself ("Their outcomes
   give no causal estimate"). The boss table does show what a change would do, because the boss assignment is random.
2. **By Sol's own estimate, its best follow-on is smaller and costs more than DC.** Sol plans for a shop intervention
   at +0.1 to +0.3 points, of either sign, and sizes +0.3 at 1,465-4,650 deals, or 22-76 Mac hours with full pairing.
   DC's forecast below is +0.3 to +0.6 points at about 10-30 Mac hours.
3. **This kind of round has come back null before.** Round 24's records study read "little to act on". B1 (Round 28),
   PAO and RB found little to act on among existing shop actions too. Sol's study is a records study of shop decisions
   of the same kind. Its direct win effect is 0 by design. It also has no hard end, because its stop rule ("when the
   evidence runs out") is not a number.

None of these objections applies to Sol's trace as **one bounded track** that feeds Round 31 and the learning lane.
That is the role it has in (c).

## (a), (b) or (c): win gain per Mac hour and the risk of another null round

| | Direct win effect | Mac hours | Null-round risk |
|---|---|---|---|
| (a) Sol's study | 0. Its follow-on is +0.1 to +0.3 (Sol) | 0, then 22-76 for a follow-on verdict | High: same kind as Round 24 |
| (b) DC with its own facts | +0.3 to +0.6 (below) | about 3 for Stage A, then about 10-30 | Cheap early stops (F1, F2), then power risk |
| (c) merged | the same as (b), and (a) supplies the next candidate | the same as (b) | the same as (b). The trace uses only Linux time |

Option (c) beats (b) only because the trace runs on Linux while DC waits on facts and the Mac. Without the frozen
rule, (c) would turn into (a).

## DC forecast, corrected against the records

- **If every game owned the voucher.** At Ante 8, a reroll draws uniformly among the four showdown bosses not yet
  used. The engine picks the least-used eligible bosses (`jackdaw-core/src/select.rs:161-201`), and the current one is
  already counted as used. The gain per fight is the current boss's loss rate minus the mean of the other four.
  - LHF world: Vessel +19.9, Acorn +18.3, Heart +9.2 wins per 3,000 games, **47.4 in all = 1.58 points**.
  - Control world: 45.1 per 3,000 = 1.50 points **(recomputed)**.
  - Round 1 gave 43.1 for the control world. Its `a9.py` weights the other bosses by how often each was fought.
    Uniform weighting matches the engine's draw. The two differ only by sampling noise in the boss mix.
- **Who owns the voucher (a model, not a measurement).** In the engine, each ante's voucher is drawn from its own key,
  `Voucher` plus the ante number, with resamples on a separate `_resample` key (`jackdaw-core/src/pools.rs:200-218`).
  No game redeems a voucher: shop19 found none in 900 arm-AO games while a redeem was legal
  (`shop19/facts/money.md:130`). So the base pool of 16 never changes, and the voucher list should depend on the deal
  alone. That gives 1 chance in 16 per ante, which matches 341/5,412 = 6.3% (`shop19/facts/out/money.txt:65`).
  Applying it to the shop visits each game could afford (LHF world, Ante 8 Boss entrants):
  - buy with at least $10: P(owned by the Ante 8 Boss) = **0.38**;
  - keep the $25 floor (buy only with at least $35): **0.29** **(recomputed, `r2_own.py`)**.
  - This is not confirmed. The 341 counts offer-visits on 300 deals seen by three copies, and the counts per key run
    from 198 to 423. Measuring the real share is F1's job.
- **Cash at the reroll (a check round 1 left out).** 208 of 212 Ante 8 entrants on Heart, Acorn or Vessel had at
  least $10 (98%). Only 76 (36%) had at least $35, because RR78 spends down to the $25 floor **(recomputed,
  `r2_cash.py`)**. So the reroll must be allowed below the floor. At Ante 8 that costs nothing: no shop follows the
  last boss.
- **Ante 8 forecast:** 1.58 x 0.29-0.38 x 0.98 = **+0.45 to +0.59 points gross**. The 1.58 is in-sample: the same
  block picks the list. Round 1's held-out figure from Round 27 (966000-966599) is 1.43, which gives +0.41 to +0.53.
  Both are before the $10 purchase, the never-seen voucher channel in the observation, and the 55-78 fights behind
  each boss's rate.
- **Antes 5-7: an engine fact changes the design.** The `boss` key is a stream that advances on every draw
  (`jackdaw-core/src/rng.rs:602-620`), and the reroll draws from that same stream (`select.rs:122-129`). So a reroll at
  Antes 5-7 re-draws every later boss, the Ante 8 one included. In those treatment games the boss stops being fixed by
  the deal, which breaks the clean comparison of Ante 8 bosses by arm. It also adds noise, and it spends $10 below
  the floor while shops still follow. Round 1 put this part at only +0.07 to +0.16 points, and that figure depends on
  how the game continues afterwards. **I recommend an Ante 8-only list (Vessel, Acorn, Heart) as the default.**
  Wall, Needle and Water at Antes 5-7 become an option the plan council decides explicitly.
- **Central forecast: about +0.45 points (range +0.3 to +0.6) with the Ante 8-only list.** An Ante 8 save is worth one
  blind, so +0.45 points is about +0.005 blinds per game. Wins are the primary, as round 1 said.

**Power.** A treatment game diverges at the purchase, not at the boss. Two copies on the same deal disagree on the win
in 162 of 3,000 copy pairs in the LHF world (5.4%), and in 152 of 3,000 in the control world (5.1%) **(recomputed)**. Treat that as the discordance of a diverged
game. Then the deal-level standard deviation among offered deals is about 0.13. If DC is offered on about 37% of
deals, a population effect of +0.45 is about +1.2 points inside the offered set. That needs about 900 offered deals
(5,400 games, about 13 Mac hours at Sol's 14.2 hours per 1,000 two-arm deals). At +0.3 it needs about 2,000 offered
deals (about 29 hours). This is why the voucher screen (F1 plus an off-trigger identity check) is required, not
optional. On deals where DC is never offered, the arms are identical by construction. RR78, another lever that
changes late shops, had a deal-level SD of 0.073 **(recomputed)**, in the same range. The SD assumes the three copies'
differences within a deal are independent. A positive correlation between them raises N, and Stage A measures it.

**A sharper screen for the plan council (not designed here).** With the Ante 8-only list, no reroll happens before
Ante 8, so the `boss` stream sees the same draws in both arms. The Ante 8 boss is then the same in both arms until the
reroll, and is fixed by the deal. The whole reroll effect then sits in deals with two deal-fixed facts: Director's Cut
offered, and a listed boss at Ante 8. That is roughly 0.37 x 0.62 of deals. The other offered deals carry only the
cost of the purchase, so the plan must still sample them to measure that cost.

**Stage A can reuse the Round 29 games as its control, after a sampled identity check on the new route.** The
LHF-world game exists for all 3,000 copy-deals of 980000-980999. The control fills were identical under Round 29's code;
a new admission must show it replays them exactly. Stage A then plays only the treatment arm, on the DC-offered deals F1 lists: about 370 deals, 1,100
games, about 3 Mac hours. It measures discordance, firing counts, the boss mix after rerolls, and early-ante harm.
These deals are spent, so Stage A gives no verdict.

## The merged Round 30 I support, with its frozen go-forward rule

**Stage F, Linux, no Mac games. Two tracks.**
- **Track D (DC feasibility):**
  - F1: the no-play voucher list for the candidate fresh block and for 980000-980999. Build it with the engine method
    plus a replica, as `scripts/boss_list.py` was built. Stage A's logged offers check it.
  - F2: the RerollBoss path probe on one deal, outside any verdict block, cited line by line against
    `button_callbacks.lua:2718-2797`: $10 debited, once per ante with Director's Cut, the least-used draw, the new boss
    in the blind record and in obs v2.
  - F3: the deadly list, frozen from **Round 27 (966000-966599) and Round 29 Stage B only**. The 300-deal panel stays
    out, because it is the headline evaluation set. Round 1's F3 included it, and I correct that here.
  - The cash policy: buy at at least $35, or at at least $10, chosen once; reroll at Ante 8 at at least $10.
- **Track S (Sol's trace, bounded):** one joined readout of the Ante 7 Big Blind and the Ante 8 losses, with winners
  in the denominator, and one mechanism brief, capped at about one working day of Linux time.

**Go-forward rule, frozen before Stage F starts:**
1. **DC goes to Stage A** when all of these hold:
   - F1 shows Director's Cut offered at Antes 1-8 on at least 25% of the candidate block's deals (the model expects
     about 40%);
   - F2 passes every check;
   - the council's honesty ruling is recorded and the owner has been told.

   DC does **not** wait for Track S.
2. **DC Stage A stops** on any of these rules:
   - fewer than 30 rerolls per copy;
   - Ante 2-4 harm beyond the pilot's noise;
   - a Stage B projected at more than about 30 Mac hours. Judge this at the central forecast (+0.45 points), using
     Stage A's measured discordance and its correlation between copies. My model gives about 13 hours.

   If the win test fits only at the central forecast and not at +0.3, Stage B still runs. Its fallback judgement is
   the mechanism readout: the Ante 8 Boss win rate by arm on deals with a listed boss. The Ante 8-only list keeps the
   boss fixed by the deal, which makes that readout clean.
3. **Track S produces a Round 31 candidate** only when it finds a public-trigger action that recurs across all three
   copies, with exposure times plausible effect of at least +0.3 points, inside one block of about 1,000 deals.
   Otherwise it closes as a facts note for shop26 Stage C and the learning lane.
4. **If DC stops** at F1, F2 or Stage A, the Mac time Round 30 reserved goes to a Track S candidate that passed rule
   3. If none passed, it goes back to shop26 Stage C.

Relation to shop26 Stage C: as in round 1. One change from LHF2RR78AOa4 each, a shared LHF-admission mechanism, the
Mac-claim rows in the campaign log, and disjoint deal blocks.

## Ruling on honesty (brief item 6)

**DC is honest, and not a loophole in the AGENTS.md sense.** It does not stall. It is not reward hacking, since no
reward exists at test time. It exploits no simulator fault. It does not inflate blinds: a win still means beating eight
bosses, the last an Ante 8 showdown boss at its full target. That is unlike Hieroglyph and Petroglyph, which AOV
excluded because they lower the ante (`shop19_plan.md:137-142`, file, via round 1). Director's Cut is a priced feature of the real game,
and human players use it.

The ruling holds only if all five of these conditions hold:
1. The rule reads only public information at decision time: the shop's voucher, the cash, the boss shown at blind
   select, and the frozen list. It never reads future vouchers or bosses.
2. The engine path matches the Lua (F2). Any mismatch stops the round.
3. The rule never buys Retcon, so the arm stays one change from the baseline.
4. Wins are reported by final boss and arm, with games that used a reroll shown separately. The write-up says plainly
   that the gain comes from avoiding hard bosses, and that the agent's strength against those bosses is unchanged.
5. The owner hears this in plain words before any fresh game.

## Sol's numbers: checked or not

**Confirmed (recomputed, LHF world unless stated):**
- Ante 8 Boss: 341 entrants and 105 wins. Acorn 68/78 lost, Heart 58/74, Vessel 57/60. 212 met one of the three and
  183 of them lost.
- Ante 7 Big Blind: 241 lost of 947 entrants, median 76% of target, 98 of those losses at 80% of target or more.
  Control world: 209 of 878.
- Ante 8 Big Blind: 37 lost of 378 entrants, median 82%, 20 at 80% or more.
- Round 29 win-difference SD across deals: 0.0408. RR78 SD: 0.073, with 66 against 51 wins (+0.83 points). Sol's
  sizing arithmetic (about +0.36 points resolvable at 1,000 deals; 1,465 deals for +0.3).
- Worker seconds: 96.3 over 2,700 control games and 117.3 over 1,155 LHF games.

**Not checked:**
- the 102.3-second blend and the 14.2 Mac hours per 1,000 deals (I used them as given);
- the lookahead-estimate counts (188/241, 49/58, 53/57);
- the 847/213 RR preflight counts;
- the reach counts (1,882 / 982 / 383);
- the House numbers (336, 88, 24/248);
- the shop18 recomputations;
- the panel's 28/900.

On brief item 3: shop19 `money.md:130` shows that the network never redeems a voucher, but for arm AO only. Whether
that holds on the LHF2RR78AOa4 route is left to F1's off-trigger identity check.

My AGREE below is to this merged definition only. To Sol's records study alone, unchanged, I DISAGREE, for the three
objections above.

VERDICT: AGREE
RECOMMENDATION: Round 30 should be one Linux facts stage that checks DC's feasibility (no-play voucher list, RerollBoss path check, deadly list frozen from Round 27 and Round 29 Stage B, Ante 8 bosses Vessel, Acorn and Heart by default) alongside a one-day bounded trace of Sol's Ante 7-8 losses, under a go-forward rule frozen in advance: DC enters its spent-deal Stage A and then a screened, deal-paired win test of LHF2RR78DCAOa4 against LHF2RR78AOa4 if F1 finds the voucher on at least 25% of deals and F2 passes, without waiting for the trace; the trace yields a Round 31 candidate only if it finds a repeatable public-trigger action worth at least +0.3 points.
