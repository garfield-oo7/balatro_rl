# Round 31 choice of lever: Opus seat, round 1 (23 Nov 2026)

Seat: Opus 5.5 (claude-opus-5-5, high). Brief: `notes/decisions/rust_port/round31/lever_brief.md` at round30 head
6ae464046. Read-only: no code edits, commits, games or training. Diagnostics: one Python process (standard library),
`nice -n 10`, over the archived Round 29 Stage B outs `/home/lostcase/personal_projects/balatro_rl/archive/round29/out/
B??_{control,treatment}/ckpt/*.jsonl.gz`, joined to `data/round29_lhf_980000/pairs.csv`. Scripts and outputs are in
`/tmp/round31_lever_opus/` (`load.py`, `trig.py`, `calib.py`, `trig2.py`, `reach.py`, `econ_load.py`, `econ2.py`).
**(recomputed)** marks a number from my own pass. Every other number names its file.

"LHF world" is the baseline LHF2RR78AOa4 on 980000-980999, built the way Track S and Sol built it: the played LHF game
where Round 29 played one, else the control game (the zero fill). All 3,000 joined outcomes equal `pairs.csv` on blinds
and wins **(recomputed, `load.py` asserts it)**. These deals are spent. Everything below from them is descriptive and
in-sample. None of it is verdict evidence.

## Recommendation

**Round 31: the last-hand dig (LD).** Today the hand player (LH, and LHF's plain path) sometimes plays a hand it already
knows falls short on the blind's last hand, while discards are still left. LD changes that one choice: in that state
it discards first, and plays only when it runs out of discards or finds a hand that clears. Judge LD on blinds. Its win
effect is probably too small for any affordable block to read, and the plan must say so up front. **Turn the offer log
on in both arms of the fresh run**, if an identity check shows it changes no game. Then the 3,000 fresh baseline games
also become the shop-offer record that Track S lacked. That gives Round 32 the evidence it needs to aim at deck strength
before Ante 7.

In plain words: LD is a cheap fix whose direction is nearly certain and whose effect is small. It is the last clean
hand-play gain I can find; the evidence below says hand play is close to its ceiling. The bigger prize is the shop. We
cannot aim a shop lever until we know what the shop offered, and LD's control run can record that at no extra Mac cost.

I would rather say this plainly than inflate a forecast. **No candidate on the table has a credible win forecast above
about +0.3 points.** LD is the only one whose sign is close to certain and whose effect a block of about 1,000 deals can
measure, on blinds.

## Hypothesis and scope

**What happens now.** Both rules end their choice with `max(acts, key=lambda kv: (kv[1], kv[0][0] == "play"))`. That
means "the option with the highest estimated chance to clear, and on a tie, play". The sites are
`scripts/lookahead_hand_rule.py:392` (LH v2) and `scripts/lhf_rule.py:714` (LHF plain path). The same rule is at
`lookahead_hand_rule.py:189` (LH v1), `lhf_rule.py:627` (LHF hidden path, ties to play via `j in is_play`) and
`rust_baselines.py:444` (legacy). The search looks 2 actions ahead with 8 sampled draws, then plays greedily without
discarding (`LookaheadV2.greedy_playout`, `lookahead_hand_rule.py:289-300`). On the last hand (`hands_left == 1`), the
play option is worth exactly 0 when the best play falls short (`options`, line 315). If every discard line also
samples 0, the tie goes to play and the blind is lost. The shop20 facts named this tie in passing ("A 0/1 value ties
every option at 0 when no line wins, and the rule then plays where a random-draw search might discard",
`shop20/facts/facts.md` B2). Track S found its footprint at the Ante 7 Big (146 of 154 losses with discards left had an
LH estimate of 0, `round30/facts/trackS.md` section 1).

**The hypothesis.** On the last hand, when the best play cannot reach what is still needed and a discard is legal,
discarding first never lowers the chance to clear this blind, and sometimes raises it. Every blind saved this way
continues the game. Some of those games go on to win, directly when the save is at the Ante 8 Boss.

**Why the change cannot hurt (it can only act on a blind the baseline loses).** In that state the baseline plays a hand
that scores below the remaining need, with no hand left after it, so it loses the blind. The records agree:
- Of the 1,388 times this exact state occurred, the blind was beaten 5 times **(recomputed, `calib.py`)**.
- All 5 had Mr. Bones on the entry board and not on the end board, so Mr. Bones saved them **(recomputed, `reach.py`)**.
- Outside Mr. Bones, the baseline lost the blind 1,383 of 1,383 times.

So LD changes only games that the baseline ends at that blind. Up to the first trigger the two arms are the same game.
After it, the baseline's game is over, so the treatment can only gain blinds and wins. Three small exceptions, each
closable in the plan:
1. **Mr. Bones held:** exclude it from LD (5 rows).
2. **Face-down cards (the LHF hidden path, 112 triggers):** a play that fails in all 8 sampled worlds might still clear
   with the true cards, so LD could lose a blind there. I propose excluding the hidden path from LD's first version.
3. **Random score effects** (Lucky cards, Misprint, Bloodstone): the honest preview can differ from the real hand. In
   these records none occurred: 0 of the 1,383 non-Bones triggers was beaten.

**Scope.** One change from LHF2RR78AOa4, with AO kept (`ao=True`). AO2 stays out. Shop, RR, LHF's honest views and
the network are untouched. It is a hand-play rule on public information: the deck's draw order stays unseen, and the
existing honesty gates apply. It is never a reward term. It matches the owner's own design idea for hand play
(`notes/design_ideas.md:5-16`: "for each discard subset, P(reach a hand with score ≥ target within remaining
hands/discards)"), used as a rule, not a reward.

### What differs from earlier negatives and near misses

- **Round 28 (B1)** also had a clean trigger, and it gave net +1 flip in 388 pairs: its extra rerolls changed the
  boss's result in only 3 games (entry 67). LD differs in four ways:
  - its exposure is 46% of games, not B1's 353 floor stops;
  - it acts inside the fight that ends the game, not one shop earlier;
  - it is judged on blinds, which a no-loss rule makes cheap to read, not on wins;
  - its pilot can stop it after about 3 hours.

  B1's lesson still applies: few flips, so the plan must not promise wins.
- **shop20 A2** already found that losses ending with discards unused end on a play (`shop20/facts/facts.md` A2: 328
  and 200 such blinds). It named the 0/1 tie in B2. It never tested a rule that breaks the tie. LD is that test, kept to
  the one state where the play is a sure loss.
- **shop20 B1** found that more draws (16 instead of 8) were unreadable on 7 deals, and 4 draws lost nothing. LD does
  not ask for a stronger search everywhere. It changes the choice only where every option ties at 0, so B1's flat curve
  does not predict LD's effect.
- **Track S S3** (an LH estimate under 0.5 at entry, with a deeper search) failed rule 3: no record gave a basis for its
  save or risk rates. LD's risk rate is 0 by construction, and its pilot measures the save rate directly.
- **Audit P5** (analytic odds plus a value for unused hands) changes LH's estimates everywhere. LD leaves every estimate
  alone. P5's broad version is alternative 3 below.

## Forecast and exposure

### Exposure (recomputed, `trig.py`, `trig2.py`)

The trigger is the last LH-family decision of a lost blind with `hands_left == 1`, `discards_left > 0`, LH chose play,
and `best_value == 0` (the search ran, and every option sampled 0).

| LHF world, 980000-980999, 3,000 games | Count |
|---|---:|
| Lost games | 2,895 |
| Lost games ending on a trigger | **1,383 (46% of all games, 48% of losses)** |
| Distinct deals with a trigger in at least one copy | 781 of 1,000 |
| Triggers by copy | 446 / 470 / 467 |
| Control world (LH2RR78AOa4), same deals | 1,150 of 2,896 lost games |

Triggers by blind, with the share of that blind's losses (LHF world): Ante 5 Boss 232 of 475, Ante 6 Big 108 of 273,
**Ante 6 Boss 395 of 606, Ante 7 Big 150 of 241, Ante 7 Boss 241 of 323, Ante 8 Boss 152 of 236**, other cells 105.
By boss key, the largest are Big 300, The Wall 135, The Needle 124 (a one-hand blind: every decision is the last hand),
Violet Vessel 55, The Plant 51, The House 50 and Crimson Heart 49.

**Discards left at the trigger:** 1: 414, 2: 184, 3: 174, 4: 599, 5 or more: 12. So 599 triggers (43%) never discarded
in that blind at all. Earlier in the blind, all-zero ties at `hands_left >= 2` also went to play: 3,102 such decisions
in lost blinds and 365 in beaten blinds. LD does not touch those. They belong to the broader alternative 3 below.

### Most triggers cannot be saved (recomputed, `calib.py`, `reach.py`)

**1. How short the best play is.** The best play scores a median of 0.27 of the remaining need (q75 0.44, q90 0.59).
Only 251 of 1,383 triggers have a best play at 0.5 of the need or more. 26 reach 0.8.

**2. LH's own estimate is well calibrated where it is not 0.** For the first last-hand decision with a search in each
blind, the share of blinds cleared, by LH's estimate:

| LH estimate | Blinds | Cleared | Share cleared |
|---|---:|---:|---:|
| exactly 0 | 1,299 | 5 (all Mr. Bones) | 0.004 |
| above 0, up to 0.05 | 30 | 0 | 0 |
| 0.05 to 0.1 | 18 | 1 | 0.056 |
| 0.1 to 0.2 | 65 | 10 | 0.154 |
| 0.2 to 0.4 | 107 | 27 | 0.252 |
| 0.4 to 0.7 | 133 | 63 | 0.474 |
| 0.7 to 1 | 520 | 406 | 0.781 |

A 0 is the search's reading, not proof that the blind was lost. But where LH did discard on low estimates (above 0 up
to 0.05), it cleared none of 30 blinds.

**3. With 1 or 2 discards left (598 triggers), the search already covered every line** (discard, discard, play) and
sampled 0. The chance of a save there is probably about 1-2%: the 8-draw sampling can miss a 10% line, but the
calibration rows above bound it.

**4. With 3 or more discards left (785 triggers), the third and fourth discards are beyond the search's reach.** But
this group is the furthest short: median best play 0.22 of the need when 4 discards are left.

**5. Reach against the game's own hands.** I compared the remaining need with the best single hand the same game scored
in this blind or the two before it (`hands` stream):

| Group | Need ≤ best recent hand | Need ≤ 1.5 x best recent hand | Further |
|---|---:|---:|---:|
| 1-2 discards left (598) | 146 | 232 | 220 |
| 3+ discards left (785) | 45 | 176 | 564 |

### Win forecast

**Method.** I used the share of games that go on to win after clearing each blind **(recomputed, `calib.py`)**:
- Ante 5 Boss 0.056, Ante 6 Boss 0.107, Ante 7 Big 0.149, Ante 7 Boss 0.274, Ante 8 Big 0.308, Ante 8 Boss 1.
- A deck that nearly lost is weaker than the average deck that cleared. So I multiplied every rate except the Ante 8
  Boss by Round 29's ratio for saved games, (6/44) / (104/334) = 0.44 (`advisor/round29_verdict_opus_r1.md` Q3).
- "Wins if every trigger in the cell were saved" (the win weight): need ≤ 1.0 x best recent hand 22.9; ≤ 1.5 x 47.7;
  further 151.6 per 3,000 games. Ante 8 Boss triggers carry most of the last group, and 55 of those 152 are Violet
  Vessel.
- LD excludes the 112 face-down (hidden-path) triggers, which leaves 1,271. On those **(recomputed, `reach_nofd.py`)**
  the win weights are 21.9, 45.8 and 147.1, and the forecast below barely moves (2.6 wins instead of 2.7).

**Assumed save rates by cell** (my judgment, bounded by the calibration rows above):

| Cell | Save rate |
|---|---:|
| 1-2 discards, need ≤ 1.0 x best recent hand | 3% |
| 1-2 discards, need ≤ 1.5 x | 1.5% |
| 3+ discards, need ≤ 1.0 x | 8% |
| 3+ discards, need ≤ 1.5 x | 3% |
| further | 0.3% |

**Forecast:**
- About **3 extra wins per 3,000 games, +0.1 points** (range 1-8 wins, +0.03 to +0.27 points), with no wins lost.
- About **20 saved blinds per 3,000 games** (range 10-45). Each adds about 3 blinds with what follows (Round 29's
  saved games went 2.8-4.4 blinds further). That gives **+0.02 blinds per game** (range +0.01 to +0.045).

**The ceiling from the closest prior evidence.** shop20's diagnostic LH that peeks at the true draw order beat LH2AO
by only **+0.167 blinds at depth 2 and +0.244 at depth 3** (`shop20/facts/facts.md` B2; wins 14 and 15 against 10 of
450). Perfect draw knowledge inside the search therefore buys about +0.2 blinds. Any honest hand-play change gets only
part of that. LD is a narrow slice. This is the main evidence that **hand play is close to its ceiling**, and that a
large win gain has to come from deck strength.

## Measure and cost

**Primary: blinds.** Paired by deal and copy: the mean over the three copies per deal, then the mean and a 95% interval
over deals, as in Round 29. Wins are a declared secondary. Report the gained and lost wins by distinct deal, with an
exact sign test, because copies of a deal share the boss and saves cluster within a deal.

**Why blinds.** No loss is possible by construction, so most deals score 0. Assume about 22 deals each gain about 1
blind (the mean of the copies):
- the deal-level sd is about 0.15, so the standard error at 1,000 deals is about 0.005;
- +0.02 is then about 4 standard errors, and +0.01 about 2.

**Wins cannot be read at a feasible size.** At 3 expected gained wins and 0 lost, a two-sided exact sign test by deal
needs at least 6 gained deals and 0 lost to reach p < 0.05. That would take about 2,000-3,000 deals, which is about 30-50 wall
hours, for +0.1 points. **I flag LD's win effect as below what a feasible block can see.** It is judged on blinds and
saves. Its win count is reported as descriptive.

**Design: the treatment plays only where it can differ** (the Round 29 pattern):
1. Play the control LHF2RR78AOa4 on all 3,000 games.
2. Play the treatment only on control games that hit a trigger (about 46%).
3. Play a hash-chosen skip check of about 90 non-trigger games to prove they do not differ.

The trigger is read from the control's own LH log, so no new screen has to be proved.

**Mac hours.** Worker seconds come from the archived checkpoints, `trig2.py` **(recomputed)**: 103.0 s per game over
all 3,000, 123.4 s over the 1,383 trigger games. Sol's 96-117 s in the brief agrees. Wall hours are worker seconds / 12
workers x the project's planning wall factor 1.42 (Round 29 sizing, `advisor/round29_verdict_opus_r1.md` Q1; Round 30
sizing f 1.42):

| Unit | Games | Wall hours, W = 12, f 1.42 |
|---|---:|---:|
| Stage A pilot on spent 980000-980999, all trigger games replayed in the LD arm | 1,383 | about 5.6 |
| Same, stratified: all Ante 7-8 triggers (568) plus a hash-chosen quarter of the rest | about 770 | about 2.9 |
| Smoke and identity (Mac and Linux, including the offer-log identity check) | about 30 | about 0.5 |
| Stage B control, fresh 1,000 deals | 3,000 | about 10.2 |
| Stage B treatment on trigger games, plus skip check | about 1,470 | about 5.9 |
| **Total, stratified pilot and N = 1,000** | | **about 19.5** |

**N is sized from the pilot, not fixed at 1,000.** Use 80% power at two-sided 5%: N = 7.85 x sd² / effect². At sd 0.15
that is about 440 deals for +0.02 and about 790 for +0.015. So Stage B likely needs 500-800 deals, about 8-13 wall
hours, with 1,000 deals (about 16 h) as the cap.
The LD choice itself is cheap: it acts at most a few times per lost blind. Re-price it at the smoke.

**Build costs to count** (each a reviewed build item):
- **A new module** (for example `scripts/ld_rule.py`) holding subclasses of `LookaheadHandV2Var` and the LHF hand that
  override only the final choice, with their own config and identity pins. Do not edit `lhf_rule.py` or
  `lookahead_hand_rule.py`: the checkpoint identity pins `lhf.module_sha256` (`lhf_rule.py:68-77`), and LH's
  `config_v2` is pinned too, so editing them would break the baseline arm's match to its own record. LH's seed
  counter `k` only advances differently after the trigger, so the prefix stays identical. Neither file is in
  `V2_SOURCES` (`public_view.py:438-439`), and a new module need not be either.
- A Round 31 LHF admission route (the pinned code admits LHF only on the Round 29 and Round 30 routes).
- Lifting `ROUND30_RESERVED` / `ROUND30_HELD` (`scripts/rust_scripted_shop.py:468-470`, `:508`) for the chosen block.
- A Round 31 checker (prefix, skip-check, no-loss and AO gates). Fix the two Linux-only Round 30 test fixtures on the way.
- The offer-log flag in both Stage B arms, after an identity check. The offer log exists (`shop_offers`,
  `rust_scripted_shop.py:1462-1471`, `:1786`). Stage B ran with it off (`trackS.md` section 2).

**Deals.** Fresh 983000-983999, the first 1,000 of the released 983000-985999 block. Its Track D rescan and voucher
and boss lists are on file (`round30/facts/block_rescan_freeze.md`). It does not overlap Stage C's blocks.

## Facts and stop rules before a plan

**No-games facts (Linux):**
0. **Look for a measured save rate first.** shop20 A4 lists 995 decisions where the network discarded and LH's label
   was a hopeless play (shop18 AOS labels, 941000-943599, `shop20/facts/facts.md` A4). Those labels are not in the
   Linux `archive/`. If the Mac or `~/balatro_backup/` still holds them, count the clear rate for the last-hand cases.
   That rate would replace my judged save rates.
1. **Confirm which tie-break sites the LHF2RR78AOa4 path calls**, and that `best_value == 0` in the log equals "every
   searched option is 0" on both the LH v2 and LHF plain paths (the log writer is `LookaheadHandV2Var.note`,
   `lookahead_hand_rule.py:467`).
2. **Freeze the LD choice.** At a trigger, choose among the legal discards (excluding Mr. Bones states and the hidden
   path). My proposal:
   - rank by the sampled chance that the best play after drawing reaches the need, searched to the end of the
     remaining discards with a fixed greedy dig;
   - break ties by the mean of min(1, best play / need), then by fewer cards discarded;
   - at the next decision, LH's normal rule runs again.

   The plan council may prefer the simpler expected-ratio rule. Either way, freeze it before the pilot.
3. **Count the triggers on the 300-deal panel's LHF2RR78AOa4 outs** as a cross-check of the 46% exposure. Count again
   on the Round 27 records with the control arm.
4. **Price the offer log.** Rows per game and storage per 3,000 games. Confirm that it reads only the snapshot the step
   already took.

**Stage A pilot** (spent 980000-980999, descriptive, about 3-6 wall hours). Readouts:
- saves by cell (the reach table above), blinds after a save, and wins (in-sample);
- LD seconds per decision;
- prefix identity to the first trigger against the archived game.

Stop rules, all fixed before the pilot:
- **Validity (stop and fix):** any prefix mismatch before the first trigger; any difference in a skip-check game; any
  paired loss of a blind or a win. By construction there should be none, so one is a defect.
- **Mechanism floor (stop and write up as facts):** fewer than 10 saved trigger blinds across the pilot, or a projected
  Stage B blinds effect under +0.01 per game.
- **Cost:** a projected Stage B above 16 wall hours at the measured timings and wall factor. The plan freezes the region rule (launch,
  council or stop) in advance, as Round 30 did.

**Go to Stage B** only if the projected effect is at least +0.015 blinds per game, with at least 80% power at N ≤
1,000 deals inside the budget.

**Stage B stop and route rules:**
- HELPS if the lower end of the blinds interval is above 0 and every gate passes.
- Any paired loss is a gate failure, not noise.
- Wins are descriptive.

**What would refute LD's hypothesis:** a pilot save rate near 0 in the "need ≤ best recent hand" cells. That would mean
the remaining discards cannot close the gap with these boards, which would itself support "deck strength limits wins".

**What the offer capture must deliver for Round 32:**
- per shop visit, the offered jokers, planets, packs and vouchers with their costs, joined to what was bought;
- counted before the Ante 7 Big for losses and clears alike (winners stay in the denominator).

That lets Track S's S1 (an affordable Planet for the main hand) and a cash-at-Antes-3-6 rule be counted. It does not
give a pre-action deck snapshot. If Round 32 needs one, a small capture on spent deals comes first.

## Relation to shop26 Stage C

- **Independent in mechanism.** Stage C trains the network's own Blueprint buying and keeping under the reorder.
  It evaluates P against O and OT without LH or RR (Stage C draft section 0, baseline note; section 2, evaluation). LD changes only scripted hand play on the
  last hand. Neither changes the other's arms. If AO2 later passes its own test (draft section 10), LD carries over
  unchanged.
- **Deals.** Stage C uses 971000-971999, 973000-973999, 934000-939999 and replays the probe block 925500-926999, with a
  new block such as 944000-949999 for the AO2-vs-AO test (draft section 8). LD uses 983000-983999. No overlap.
- **Mac time.** LD needs about 13-20 wall hours on the Mac. Stage C needs about 1.5-1.8 hours of training plus 1.1-1.9 hours of
  evaluation per 1,000 games per copy (draft section 7). Take turns through `mac-claim` rows in the campaign log, and
  never stop the other thread's job.
- **A shared benefit.** Round 31's offer log on 3,000 fresh baseline games counts affordable copier offers on the
  LHF2RR78AOa4 route. That is the audit's P2 question and Stage C's count-floor worry (draft section 5.3). Send Stage C
  the counts.
- **LD does not touch** `native/` or `V2_SOURCES`, so it imposes no hold on Stage C.

## Alternatives ranked

Each entry gives its forecast in win points, its exposure, its measure and cost, and how it relates to earlier work.

### 2. A shop-records capture alone

**What:** a facts pass that replays the spent block with the offer log on, no verdict.

**Choose this if LD fails its facts or pilot.**

**Forecast:** 0 directly.

**Cost:** about 7 Mac hours (or Linux time) for 3,000 LHF-world games, or less on a stratified subset.

**Why it is needed:** Track S closed because no game had an offer menu: 0 of 3,000, and 7,966 Ante 6-7 visits without
one (`trackS.md` section 2). Every earlier shop study ran into the same wall: Round 24 ("little to act on"), shop22 (RB,
exposure 24 of 450) and B1 (net +1 flip).

The economy question is real. **(Recomputed, `econ2.py`, LHF world per game:)**
- The network rerolls about 4.9 times per game, spending about $24.
- RR rerolls about 8.5 times per game.
- At Antes 2-6, network rerolls, buys and pack openings crossed from $25 or more to under $25 2,082 times in 3,000
  games (769 of them rerolls).

Round 30 hints that cash at Antes 3-5 matters. The purchase rule's whole effect, not the $10 debit alone, was -116
blinds over the 398 Ante 3-5 buyers, about -0.29 per buyer game (brief; `round30/closeout/closeout_facts.json`). That
effect includes less interest and fewer RR rerolls afterwards. But the network's own purchases carry
value that these records cannot see. A rule cannot be aimed until the offers are known.

### 3. A broader all-zero fix (the audit's P5 family)

**What:** replace the tie-to-play at every `hands_left`, or give the rollout discards.

**Exposure:** larger. 3,102 all-zero decisions in lost blinds, and 599 triggers never discarded in the blind.

**Forecast:** 0 to +0.3 points, either sign. It can change blinds the baseline clears (365 all-zero decisions sit in
beaten blinds), and the peek ceiling caps it near +0.2 blinds.

**Cost:** about 15-16 Mac hours per 1,000 deals with both arms played in full, more if the search is costlier. A paired
loss is possible, so the variance is higher.

**Relation to earlier work:** Track S's S3 failed its rule 3 for lack of a basis for f_save and f_risk. LD's pilot
would supply the f_save basis. Run this after LD, if LD's saves in the 3+ discard cells are large.

### 4. A boss-aware Ante 8 shop, or Acorn hand play

**Forecast:** +0.03 to +0.15 points gross (Sol, `advisor/round30_lever_sol_r1.md` alternative 2).

**Exposure:** 7.1% of games reach Acorn, Heart or Vessel at Ante 8. LH logs a decision in only 4 of 78 Acorn fights
(`trackS.md`).

**Cost:** 20-36 Mac hours for +0.15, even with a screen.

**What it would be judged on:** below a feasible block, so a same-state clear rate.

**Facts and stop:** first count affordable Ante 8 offers that change the board against the shown boss. That needs
Round 31's offer log. Stop if fewer than about 5% of the 183 target-boss losses have one (Round 24's scarcity was 6.3%).

**Relation to Stage C:** none in mechanism. Its offer counts would come from the same capture.

### 5. A House refinement (with the audit's P6 sampling check first)

**Forecast:** 0 to +0.1 points.

**Exposure:** 11% of games. Round 29's House cell had 23 saves and 13 new losses
(`advisor/round29_verdict_opus_r1.md` Q3).

**Cost:** about 74-80 full-pair Mac hours for +0.1. P6 can run with no games first.

**Facts and stop:** enumerate small exact House states (P6). Stop if no decision changes.

**Relation to Stage C:** none. It is hand play at one boss.

### 6. A narrower Director's Cut

**Forecast:** about +0.2 points gross by proportion (27 of 52 rerolls pass a late-offer screen), below the +0.3 gate.

**Problems:**
- The purchase harm is not cleanly removed by a cash floor: $60-89 buyers lost 0.42 blinds per game (brief).
- The replica's concentration of listed bosses among the selected deals is unexplained (campaign log correction row
  for line 1107).

Both Round 30 verdict seats lean away from it. I do too.

**Facts and stop:** a fresh F4 headroom gate on the late-offer count and the replica's draw. Explain the replica
concentration first. Stop below +0.3 points gross.

**Relation to Stage C:** none.

### 7. A learning lever (imitation, a teacher, a training change)

**Forecast:** centered on 0. Training luck is large: shop18d - shop18c +0.252 blinds (README shop18 row), and the
shop12 and shop18 teachers both read "no measured reading".

**Cost:** high per result. Three copies per arm cannot detect +0.15 (shop19 row: 15 copies per arm).

**Facts and stop:** a measured shop-choice gap with held-out labels before any training. Stop if labels are scarce
or the taught action does not transfer.

**Relation to Stage C:** Stage C already holds the learning lane for copiers. Do not open a second trained lineage
until it reports.

## Open risks

1. **The save rate is a judgment, not a measurement.** I bounded it with LH's calibration and with the game's own best
   hands, but the archive has no pre-action snapshot (`trackS.md` section 2). The pilot exists to measure it. If saves
   come in under the floor, the round stops cheaply, after about 3-6 wall hours on spent deals.
2. **A small blinds gain may look like a non-result to the owner.** +0.02 blinds per game is under half of Round 27's
   adopted +0.049. The write-up must say that LD is a correctness fix to the hand player, sign-certain and cheap, and
   that the round's larger output is the shop record for Round 32.
3. **The no-loss property depends on the exclusions** (Mr. Bones, the hidden path) and on the honest preview matching
   the real hand. Random effects were 0 of 1,383 here, but a fresh block can differ. The paired-loss gate catches it.
4. **The offer log might not be identity-neutral.** If it changes any game, drop it from Stage B and run alternative 2
   on spent deals instead. The cost moves to Linux time.
5. **Mac availability and battery pauses.** Round 30 lost 1 h 36 min to a battery pause. Use the A2 timing treatment
   and the per-minute power gate pattern from Round 27's dispatcher.
6. **My exposure counts use the LHF world on one spent block, and I did not run a shadow LH on the network's own
   decisions.** A different block may give a different share (the control world gives 1,150 of 2,896). The panel
   cross-check (fact 3) addresses this.

RECOMMENDATION: Make Round 31 the last-hand dig (LD): on the last hand, when the best play cannot reach the remaining need and a discard is legal, LH and LHF's plain path discard instead of playing (Mr. Bones and face-down states excluded), measured against LHF2RR78AOa4 on blinds with a 3-6 h spent-deal pilot and about 8-16 Mac wall hours on fresh deals from 983000-983999, N sized from the pilot (wins declared below what the block can read), with the offer log on in both arms after an identity check as the shop facts for Round 32.
