# Round 33 choice-of-lever council, round 2: Opus seat

Seat: Opus (claude-opus-5-5, high), written 26 Nov 2026. This seat is fresh: round 1's Opus note was input, not
memory. Brief: `notes/decisions/rust_port/round33/lever_brief_r2.md` (constraints and limits from
`round33/lever_brief.md`). Read-only; no games. Scratch: `/tmp/round33_lever_opus/s3_power.py`, `grid.py`. The built-in advisor
tool (Fable) reviewed the approach before this note was written and the draft once after; its points are folded in.

**[recomputed]** marks numbers from this seat's own script. **[as read]** marks a code fact read in the file but not
run. Every other number is copied from the file cited next to it.

## Summary

- I concede the point against RRL. Nothing in Step 1 can size a training effect, and the RRL pilot is not a real
  gate. At my own central forecast (+0.10 blinds) RRL needs 65 copies per arm, over the 30-hour cap even if RR cost
  nothing inside training. **RRL is a facts step
  only in Round 33.**
- I block one thing: **S2's teacher ceiling is measured on the wrong arm.** RR78AO1C includes RR's rerolls, and on the
  parents the rerolls were worth more than R's current-shelf trades. Sol's teacher teaches only those current-shelf
  trades. A +0.30 kill on RR78AO1C would almost surely pass on value the teacher never teaches.
- The fix is one more flag on the same route build: arm **RAO1C** (AO1C plus `rao=True`: R alone, current shelf,
  Antes 4-6, before AO1). The teacher's ceiling kill moves to RAO1C minus AO1C, at **+0.24 blinds** (derived in S2,
  not the synthesis's +0.30). Cost: about 0.8 more Mac hours in
  total, because RR78AO1C shrinks to 500 deals per copy.

## 1. Answer to "no measurement sizes RRL; the pilot passes half the time at zero"

The coordinator is right on both counts, and I withdraw the RRL pilot from Round 33.

- **No measurement sizes RRL.** Its gain would come from the network learning to play around RR78. Every input
  Step 1 gives is about RR78 at fixed weights: the act rate, the ceiling and RR's seconds per game. None of them says
  how much a +1M-step continuation would change the network's own decisions. The nearest analogue, AO1 inside
  training (Stage C O), gave B_O -0.030, 95% CI [-0.181, +0.122]
  (`git show 2c897faea:notes/decisions/rust_port/shop26/stageC/c2o/c2o_result.md`). Plain continuations have been
  flat. Round 1's forecast of 0 to +0.2 blinds was a judgement, not a measurement.
- **K1 is not a gate.** At a true effect of zero, "mean RRL minus P ≤ 0.00" fires half the time. A pass would leave
  the whole decision to a verdict stage that S3 (below) shows cannot detect the central forecast at an affordable
  size. Spending about 9 Mac hours on a pilot whose pass carries almost no information is Round 32's mistake again.
- **What else in Step 1 could stop RRL?** Plainly, nothing that sizes it. S3 stops it instead: at the central
  forecast it is undetectable within the cap. So it does not reach a pilot this round.
- **What could reopen RRL later (facts, not gates).** Run RR78AO1C at reduced size (S1 below) and record the signs that
  the network works against RR78. Training could only fix such conflict if it exists.
  - **The undo rate:** how often the agent sells an RR-bought joker within one completed blind. On the parents it was
    0.05 for RR-only buys and 0.13 for k=0 buys (`notes/decisions/rust_port/round25/stageA/readoutA.txt`).
  - **The share of RR78 stops at the $25 floor.** On the parents it was 2,059 of 2,976 (same file).
  - **The agent's own rerolls and spend in the same visit before RR78 fires.**

  If the undo rate stays near the parents' level and the network's own spend rarely pushes RR78 to the floor, there is
  little for training to adapt to. A new council could reopen RRL only with a forecast that rests on a measurement
  and reaches about +0.17 blinds (+0.15 if the RR cost inside training were removed; section 3).

## 2. S1-S4

**S1: DISAGREE (block), replacement text for (b) only.** I accept (a) as written. (a) is Sol's shadow run, with Sol's
allocation and Sol's cap of 0.5 active Mac hours. Run (b) as written cannot give the teacher's ceiling:
- **How RR works [as read].** In `fire_rr` (`scripts/replacement_rule.py`, around line 1487), step k=0 is R's own
  check on the current shelf. Every later step is a reroll followed by a new R check.
- **The parents show the rerolls are the larger part.** All of these are descriptive, 150 deals per block, on the
  shop13c finals with AO and the network's hands, on two different deal blocks:
  - RRAO minus RAO: +0.591 (CI +0.339 to +0.843), with 221 RR-only trades against 126 at k=0
    (`round25/stageA/readoutA.txt`).
  - RAO minus AO: +0.313 (CI +0.181 to +0.445), on another block
    (`shop21/results/stageA/stageA_readout_v2.txt`).
  - The two blocks differ, so these numbers give a direction only. They are not added into a forecast.
- **Sol's teacher scope.** It teaches "R's current-shelf joker upgrades", Antes 4-6, and keeps rerolls out
  (`advisor/round33_lever_sol_r1.md`, "First step and cost").
- **The arm that matches is R alone.** In it, R acts only when its check passes, by one sale and one buy. The
  outcomes `free_slot`, `no_offer`, `hidden`, `stone`, `current_fail` and `no_pass` do nothing
  (`replacement_rule.py` lines 8-12 and 455-466) [as read]. So an R-only game equals its AO1C record until R's first
  trade.
- **The control already exists.** Every P copy played 939000-939999 in AO1C in C2-O (`c2o_result.md`, "Evaluation").

Replacement text for (b):

> **(b) Acting runs, one route build, two arms, all 15 P copies, before AO1, R/RR unchanged.**
> - **(b1) RAO1C (the gating arm, runs first).** AO1C plus `rao=True`: R alone, current shelf, Antes 4-6. It runs on
>   939000-939999 (15,000 games).
>   - Identity: a game with no R trade equals its C2-O record throughout (dropping timing fields only).
>   - Cross-check with (a): on the three slot-1 copies, RAO1C's first trade per copy-deal (exit, sale, buy) matches
>     (a)'s first R pass at Antes 4-6. Any remainder is explained before either run is read. Expected sources of a
>     remainder: Sol's policy-mask filter, and pairs (a) logs as rejected.
>   - Readouts: trades per copy, RAO1C minus AO1C per copy and pooled (the teacher's ceiling), and the undo rate.
>   - Cap: 2.5 active Mac hours.
> - **(b2) RR78AO1C (facts only, gates nothing in Round 33).** AO1C plus `rr78=True` (Antes 4-8). It runs on
>   939000-939499 (7,500 games).
>   - Identity: prefix-identical to C2-O up to RR78's first action.
>   - Readouts:
>     - the act rate, trades and rerolls per copy;
>     - RR78AO1C minus AO1C per copy and pooled;
>     - the same difference minus RAO1C's on those 500 deals: **rerolls plus Antes 7-8 together**, since `rr78` covers
>       Antes 4-8 and `rao` only 4-6;
>     - RR78's k=0 (current-shelf) trades at Antes 7-8, counted separately, so the two parts can be told apart;
>     - the undo rate and the floor-stop share;
>     - the agent's own spend before RR78 fires;
>     - RR's seconds per game;
>     - the copy sd at 500 deals, noted as inflated by deal noise.
>   - Cap: 1.5 active Mac hours. If the cap binds, b2 is the arm cut; b1 never is.
> - **Identity on/off** on a few games per lineage on the run host before (a) and (b). Pin a stable host id (process
>   rule 5).
> - **Status of the build:** `rao` combined with `ao_antes=ANTES_AO1` and `s26c="rec"` is confirmed as read, not
>   tested. In the exit path, R's block runs before AO (`scripts/rust_scripted_shop.py` around line 2110). The arm and
>   its route guard are the same small build as RR78AO1C.

**Cost [recomputed from cited rates]:**
- AO1C plays at about 2.7 games/s on the Mac at W=12 (pinned campaign log row 1233 at `2c897faea`), about 4.4
  worker-s per game.
- R adds about 1.0-1.5 worker-s per game: RAO 5.2-5.5 against AO 4.0-4.4 (`stageA_readout_v2.txt`).
- RR at Antes 4-6 runs 5.5-6.6 worker-s per game (`readoutA.txt`). I allow 7 s with Antes 7-8 added.

| Arm | Games | Worker-s per game | Worker-hours | Active Mac hours at W=12 |
|---|---|---|---|---|
| b1 RAO1C | 15,000 | 5.4-5.9 | 22-25 | about 1.9-2.1 |
| b2 RR78AO1C | 7,500 | about 7 | about 15 | about 1.2 |
| (b) in total | | | | about 3.1-3.3, against the synthesis's 2.5 |

**S2: DISAGREE (block), replacement text for the teacher bullet and the RRL bullet. I accept the rest.**

> **The teacher stops** if any of these holds:
> - (a) gives fewer than 180 of 900 positive copy-deals;
> - any lineage has under 30 fit or 15 probe positives (Sol's kill);
> - **the pooled (b1) ceiling, RAO1C minus AO1C over the 15 P copies on 939000-939999 (equal lineage weights), has a
>   point estimate below +0.24 blinds;**
> - later, once the teacher's spike has priced its lanes: the b1 point estimate is below mde(n)/0.5, where n is the
>   copies per arm the 30-hour cap then allows (24 per arm: +0.33; 30: +0.30; 36: +0.27; 45: +0.24).
>
> The RR78AO1C difference from (b2) does not count toward this gate. It applies only if a later council widens the
> teacher to RR's reroll decision (see section 4).
>
> **RRL is a facts step only in Round 33** (S3: its central forecast is not detectable within the cap). No RRL spike,
> pilot or lane runs in Round 33. (b2) records RRL's facts for a later council. That council may reopen RRL only with
> a forecast that rests on a measurement and reaches about +0.17 blinds (+0.15 without RR's cost inside training).

Why +0.24 and how to read it:
- **Derivation.** The threshold is the detectable effect at the largest affordable size divided by a stated capture
  rate.
  - Affordable size: by Sol's costing, 24 copies per arm (48 lanes) is about 9 Mac hours of training plus 5-6 of
    evaluation, about 15 hours. The 30-hour cap therefore fits about 45 per arm (about 17 + 10 hours) before the
    teacher's own label-bank and loss overhead, which nobody has measured.
  - Detectable effect [recomputed, noncentral t by Monte Carlo, copy sd 0.201, df 2n-6]:

    | Copies per arm | Detectable effect | Threshold at capture 0.5 | at capture 0.7 |
    |---|---|---|---|
    | 24 | 0.166 | 0.33 | 0.24 |
    | 30 | 0.148 | 0.30 | 0.21 |
    | 36 | 0.135 | 0.27 | 0.19 |
    | 45 | 0.120 | 0.24 | 0.17 |

  - Capture rate: 0.5, and that is generous. Stage C's copier teacher ended at greedy agreement 0.27-0.45 on sale rows
    and 0.73-0.82 on buy rows. On held-out probes the median joint P(sale) x P(buy | sale) was 0.009-0.034
    (`git show 2c897faea:notes/decisions/rust_port/shop26/stageC/closeout/failure_facts.txt`, lines 9, 15, 21, 24-26).
    R's trade is a sale and then a buy.
  - So the Step 1 gate is 0.120 / 0.5 = +0.24: below it, no affordable size detects even a teacher that captures half
    of R. The size-specific gate (the grid) is applied once the teacher's spike gives its real cost per lane. Sol's
    24-per-arm design needs +0.33.
- **Noise.** Report the gate with its copy-level SE: the sd of the 15 per-copy differences divided by √15. The deal
  part should be small. Games without an R trade are identical, and shop21's per-copy 95% half-widths of about ±0.2 at
  150 deals scale to about ±0.08 at 1,000.
- **The point estimate decides, even within one SE of the threshold.** A point below it stops the teacher: the gate
  is a necessary condition and the capture rate behind it is already generous.
- **Where it lands.** The parents' RAO minus AO was +0.313, so the result may land near the thresholds. That is the
  sign of a gate that can fire. Round 32's gates could not.

**If both survive, the order:** only the teacher can survive, because RRL is facts-only, so the teacher goes first.
**If the teacher stops:** Round 33 closes with Step 1's facts, and the next lever goes to a new council. That council
starts with (b2)'s readouts (rerolls plus Antes 7-8) and RRL's facts.

**S3: accept as written.** My numbers for RRL are in section 3. Sol states the teacher's.

**S4: accept as written.** Corrections 1-3 are adopted. The pre-registration rechecks the deal ledger. This seat did
not reread the campaign log rows for 927000-929999 or the guards on 983000-985999 and 953000-955999; those rest on the
brief and on Sol's round 1 citations.

## 3. S3 numbers for RRL [recomputed, `/tmp/round33_lever_opus/s3_power.py`]

Design and assumptions:
- Equal-lineage copy design, two-sided alpha 0.05, 80% power, copy sd 0.201. The RR78AO1C copy sd is unknown, and at
  1,000 deals per copy it would be a little higher.
- Each RRL copy is one +1M lane from shop13c_sK. A plain lane costs about 85.5 core-hours / 30 lanes = 2.85
  core-hours (Stage C: 30 lanes in about 5.7 h on 15 Mac cores, from the round 1 brief; not rechecked).
- RR adds 3 s per training game × 9,500 games, an estimate from the parents' RR 1.6-2.0 s and R 0.87-0.92 s per game.
  It is shown next to a zero-overhead case so the answer does not depend on it.
- The 15 existing P copies are the control, so only copies beyond 15 per arm are new plain lanes.
- Evaluation is 1,000 deals per new copy at 7 s per game.
- Mac hours assume 13 effective cores.

| True effect (blinds) | Copies per arm | Mac hours, RR overhead 3 s per game | Mac hours, no overhead |
|---|---|---|---|
| +0.08 | 101 | about 130 | about 69 |
| +0.10 (my central forecast) | 65 | about 82 | about 42 |
| +0.15 | 30 | about 35 | about 17 |
| +0.21 | 16 | about 16 | about 6 |

These are core-hour budgets, and they understate the cost. With RR running serially inside each lane, the wall time
per lane is at least about 8 h. They also leave out playing the 15 existing P copies in RR78AO1C on fresh deals, which
a verdict needs ((b2) plays them on spent deals, 500 each).

- **Central forecast:** +0.10 blinds, the middle of round 1's range of 0 to +0.2, which put about a one-in-four
  chance on +0.21 or more.
- **Verdict:** RRL is undetectable within a 30-hour cap at the central forecast, even if RR cost nothing to run inside
  training (about 42 hours). **RRL is a facts step only.**
- **The Step 1 number below which it is unaffordable:** none. Nothing in Step 1 measures a training effect, so no Step 1
  result can raise the forecast to the about +0.17 it would need (+0.15 without RR's cost inside training).
- **The 30-hour cap:** I accept it for the verdict stage.

## 4. What I checked in Sol's round 1 note

`notes/decisions/rust_port/advisor/round33_lever_sol_r1.md`:

1. **Correct: the hindsight sentence, but it does not justify dropping rerolls.** Sol writes that labelling earlier
   rerolls "only when the future shelf was good would teach hindsight". As a conditional, that is true. But RR's own
   reroll decision is computed from the current state alone [as read, `fire_rr` in `scripts/replacement_rule.py`]:
   - R's check on the shelf in view ends in `no_pass` or `no_offer`;
   - no scorer failure and no guard;
   - `reroll_stop(d, k, legal, rrc)`, which reads cash, the floor, the cap and whether a reroll is legal.

   Labelling every RR reroll decision, whatever the next shelf turns out to be, is therefore not hindsight. On the
   parents, trades after a reroll outnumbered current-shelf trades 221 to 126, and RRAO minus RAO was +0.591
   (`readoutA.txt`; descriptive, a different deal block from shop21). So the current-shelf scope leaves out what was,
   on the parents, the larger share of R/RR's value. This is a scope point for a later council, not a block on Step 1.
   (b2) measures rerolls plus Antes 7-8 on the P copies, with the Antes 7-8 trades counted apart.
2. **Correct as computed: the sizing ratio.** +0.313 / (130/450) = 1.08 blinds per exposed game. It is valid in the
   sense that matters, because R acts only by trading, so RAO games without a trade equal their AO game and all of
   RAO's effect sits in the 130 trade games. Sol's favourable case, 0.2 × 1.08 × 0.8 = +0.173, is arithmetically right.
   Its 80% retention is far above anything Stage C's teacher reached (probe joint medians 0.009-0.034,
   `failure_facts.txt`). That is why the ceiling gate above uses 0.5.
3. **Checked, and correct:**
   - The detectable effects 0.214 at 15 per arm and 0.167 at 24 [recomputed: 0.214 and 0.167].
   - C2-O's 2.7 games/s at W=12 (campaign log row 1233 at `2c897faea`).
   - "Six lanes about one Mac hour". Stage C's prereg prices C1's 9 lanes at about 1.5-1.8 Mac hours (`stageC_prereg.md`
     section 9 at `2c897faea`).
## Non-blocking notes

- If the teacher passes Step 1, its pre-registration should say whether the training scope is R alone (gate on b1) or
  R plus RR's state-based reroll decision. A wider teacher would need its own ceiling arm matched to its scope (RR at
  Antes 4-6, or R and RR both at Antes 4-8); the b2 difference mixes rerolls with Antes 7-8 trades and cannot gate it
  alone. Choosing after seeing b1 and b2 would be a forking path, so name the rule now: **R alone**,
  unless a new council round reopens it.
- The headline route for the teacher (LHF2RR78AOa4 with RR78 retained) still adds about nothing by construction where
  RR78 already trades. That part of the disagreement stands. It is not a reason to block a learned-only first test the
  owner asked for.

VERDICT: DISAGREE
ORDER: teacher first, because RRL's central forecast cannot be detected within the cap (it is a facts step only this round), while the teacher has a Step 1 ceiling gate (RAO1C minus AO1C at least +0.24) that measures what it would teach and can actually fire.
