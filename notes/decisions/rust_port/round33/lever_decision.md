# Round 33 lever decision (council passed, round 3, 26 Nov 2026)

Council: Sol (codex gpt-6.2-sol, high, normal speed) and Opus (claude-opus-5-5, high), three rounds.
- r1 (`lever_brief.md`): no vote by design. Sol proposed an R current-shelf teacher; Opus proposed RRL (RR78 inside PPO
  training) and ranked the teacher second.
- r2 (`lever_brief_r2.md`): both DISAGREE, both ORDER teacher first. Opus withdrew the RRL pilot and moved the teacher's
  effect gate to an R-only acting arm. Sol added an affordability gate.
- r3 (`lever_brief_r3.md`): **Sol AGREE, Opus AGREE**, no blocking objection. Seat notes:
  `advisor/round33_lever_{sol,opus}_r{1,2,3}.md`.

## The lever

**Teach the learned shop R's current-shelf joker upgrades (the "teacher"), gated by a no-training Step 1.** RRL is a
facts step only in Round 33. Neither training route's central forecast is detectable within 30 active Mac hours:
- teacher: +0.087 blinds, which needs 111-117 copies per arm (54-57 h);
- RRL: +0.10, about 65 copies per arm (about 42 h).

Round 33 is therefore a facts step whose gates can reopen the sizing. A Step 1 pass admits the R-only mechanism screen
to its own pre-registration and plan council. Nothing trains in Round 33's Step 1.

## Agreed text (T1-T4, `lever_brief_r3.md`)

**T1. Step 1.** No training. Spent deals 939000-939999. The 15 Stage C P copies (`shop26c2p*`). One route build, three
runs.
- **(a) Shadow.** An AO1C replay that never acts, matched to the C2-O record.
  - R's current-shelf check runs at every Antes 4-8 exit, before AO1.
  - The sale is checked in the pre-sale policy mask. The buy is checked in the post-sale mask, on an isolated copy.
  - The gate counts the first legal R pair per copy-deal on qualifying Ante 4-6 exits. Antes 7-8 are descriptive.
  - The first fully scored negative exit per game is kept.
  - Allocation: the slot-1 copy per lineage, 300 hash-ordered deals each (200 fit and 100 probe). The upper bound is
    787 qualifying copy-deals; fit/probe bounds are 176/91, 174/92 and 165/89, reproduced by both seats.
  - Cap: 0.5 active Mac h and 0.5 GB.
- **(b1) RAO1C, the gating acting arm.** AO1C plus `rao=True` (R alone, current shelf, Antes 4-6, before AO1). All 15
  copies x 1,000 deals.
  - Identity: a game with no R trade equals its C2-O record throughout (timing fields dropped).
  - Cross-check against (a) on the slot-1 copies, using (a)'s log of every exit (Opus r3 note 3).
  - Cap: 2.5 active Mac h. Never cut.
- **(b2) RR78AO1C, facts only.** AO1C plus `rr78=True` (Antes 4-8), 15 copies x 939000-939499.
  - Prefix identity to C2-O up to RR78's first action.
  - Readouts as Opus r2 lists them. RR78AO1C minus RAO1C is the joint effect of rerolls and the longer ante scope; it
    cannot separate the two (Sol r3).
  - Cap: 1.5 active Mac h. It is the first run cut if the caps bind, and it gates nothing.
- **Wording.** The acting differences are "the total effect of adding R (or RR78) to these fixed AO1C copies on these
  spent deals", not a ceiling on what a taught network would reach.
- **Identity and host.** Identity on/off on a few games per lineage on the run host before (a) and (b). A stable host
  id is pinned. A failed identity check or cap leaves the affected readout unresolved. Reprice and set the disk cap from
  the identity batch: Opus estimates about 4.1 GB at C2-O's size per game, before the R and RR logs.

**T2. Routing.** The teacher stops if any one of these holds:
1. (a) gives fewer than 180 of 900 positive copy-deals, or any lineage has under 30 fit or 15 probe positives, or under
   15 fully scored negative probe exits.
2. (a) gives fewer than **264 of 900** confirmed positive copy-deals. Missing scores that could change a stop make the
   result unresolved, which stops.
3. The pooled (b1) effect, RAO1C minus AO1C over the 15 copies with equal lineage weights, has a **point estimate below
   +0.24 blinds**. It is reported with its copy-level SE.
4. Later, after a teacher spike prices its lanes, the size-specific gate applies: b1 below mde(n)/0.5 at the n the cap
   allows. The copy sd is the larger of Step 1's measured P spread and **0.233** (Opus r3 note 1). At 45 copies per arm
   that is about +0.27 to +0.28 (Sol r3).

If gate 2 stops the teacher while b1 is at least +0.317, the stop stands, and the close-out records the conflict for the
next council (Opus r3 note 2). If the teacher stops, Round 33 closes with Step 1's facts, and a new council starts from
(b2) and RRL's facts. RRL may be reopened only with a measured forecast of about +0.17 blinds.

**T3.** Central forecasts are below detection within 30 active Mac hours for both routes, so Round 33 is a facts
step.

**T4.** Corrections:
- 934000-938999 is reserved, not played.
- 922000-926999 was spent by Stage B.
- Round 32's records are shaped by LHF and earlier RR78 actions. They are not this lever's input, and passing trades
  there are not zero by construction.

The pre-registration rechecks the deal ledger.

## For the pre-registration (non-blocking seat notes)

- **Build base.** Build from the merged head that holds Stage C's code (AO1C, `shop26_stage_c.py` admissions). The new
  arms need explicit route admission (Sol r3). Name the commit; `rao` combined with AO1C is untested (Opus r3 note 4).
- **First-trade differences.** Classify each difference between (a) and (b1) by the shadow eligibility filters and by
  policy-mask rejection. A first R trade outside the shadow filters can change later exits (Sol r3).
- **Hard constraints.** Joker reorder kept (AO1 in every arm). No reward term. AO1 stays out of the baseline. Process
  note rules 1-5 apply.
